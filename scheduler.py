#!/usr/bin/env python3
"""
Automated Competitive Intelligence Scheduler
Continuously monitors industries and processes intelligence pipeline.
"""

import os
import sys
import time
import json
import logging
import threading
import hashlib
import pickle
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv

# Import shared logging utilities
from utils.logging_formatter import setup_colored_logging

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from infrastructure.ai_adapter import GeminiAdapter
from infrastructure.search_adapter import DuckDuckGoAdapter
from infrastructure.notion_adapter import NotionAdapter
from application.use_cases import (
    GenerateBriefsUseCase,
    SaveBriefsToNotionUseCase,
    GetApprovedBriefsUseCase,
    WriteStrategyReportUseCase,
    SaveReportToNotionUseCase,
    MarkBriefProcessedUseCase,
)

# Define absolute base directory
BASE_DIR = Path(__file__).resolve().parent


def load_config(config_file="config.json"):
    """Load configuration from JSON file anchored to script directory."""
    config_path = BASE_DIR / config_file
    try:
        with open(config_path, "r") as f:
            config = json.load(f)
        return config
    except FileNotFoundError:
        print(f"Config file {config_path} not found. Using defaults.")
        return get_default_config()
    except json.JSONDecodeError as e:
        print(f"Error parsing config file: {e}. Using defaults.")
        return get_default_config()


def get_default_config():
    """Return default configuration."""
    return {
        "scheduler": {
            "enabled": True,
            "interval_minutes": 30,
            "max_retries": 3,
            "retry_delay_seconds": 300,
            "log_level": "INFO",
        },
        "industries": {
            "config_file": "industries.txt",
            "briefs_per_industry": 3,
            "delay_between_industries_seconds": 2,
        },
        "search": {
            "provider": "duckduckgo",
            "max_results": 5,
            "search_template": "{industry} market competitor trends news",
            "context_max_chars": 2000,
        },
        "ai": {
            "model": "gemini-2.5-flash",
            "temperature": 0.7,
            "max_tokens": 1000,
            "prompts": {
                "brief_generation": "You are a competitive intelligence analyst. Based on the following real-time news context about {industry}, generate {brief_count} distinct intelligence briefs. Each brief should identify a specific threat, opportunity, or market movement. Focus on actionable insights that would be valuable for strategic planning. Return as JSON array with 'title' and 'summary' fields.",
                "strategy_report": "You are a strategic analyst. Write a comprehensive 500-word strategy report based on this intelligence brief: Title: {title}, Summary: {summary}. Include strategic implications, recommended actions, and potential countermeasures. Format as a professional business intelligence report.",
            },
        },
        "notion": {
            "auto_save_briefs": True,
            "auto_process_approved": True,
            "auto_save_reports": True,
            "auto_mark_processed": True,
            "batch_size": 10,
            "databases": {
                "intel_inbox": {
                    "status_field": "Status",
                    "statuses": {
                        "pending": "Pending",
                        "approved": "Approved",
                        "processed": "Processed",
                    },
                },
                "strategy_war_room": {"title_field": "Article Title"},
            },
        },
        "monitoring": {
            "check_approved_frequency_seconds": 60,
            "max_concurrent_reports": 3,
            "report_generation_delay_seconds": 5,
        },
        "advanced": {
            "caching": {
                "enabled": False,
                "cache_dir": "cache",
                "cache_duration_hours": 24,
            },
            "backup": {
                "enabled": False,
                "backup_dir": "backups",
                "backup_interval_hours": 24,
            },
            "rate_limiting": {
                "enabled": True,
                "requests_per_minute": 10,
                "burst_size": 20,
            },
        },
    }


# Configure logging with colors and optional timestamps
show_timestamps = os.getenv("SHOW_TIMESTAMPS", "false").lower() == "true"
logging.basicConfig(
    level=logging.INFO,
    handlers=[
        logging.FileHandler("intelligence_scheduler.log"),
        logging.StreamHandler(),
    ],
    force=True,  # Override existing config
)

# Apply shared colored formatter
config = load_config("config.json")
setup_colored_logging(show_timestamps, mode="scheduler", config=config)
logger = logging.getLogger(__name__)


class IntelligenceScheduler:
    def __init__(self, config_file="config.json"):
        """Initialize the scheduler with configuration."""
        self.config = load_config(config_file)

        # Configure logging with colors and optional timestamps
        log_level = getattr(logging, self.config["scheduler"]["log_level"].upper())
        logging.getLogger().setLevel(log_level)

        load_dotenv()

        # Load environment variables
        gemini_key = os.getenv("GEMINI_API_KEY")
        notion_token = os.getenv("NOTION_TOKEN")
        idea_db_id = os.getenv("NOTION_IDEA_DB_ID")
        content_db_id = os.getenv("NOTION_CONTENT_DB_ID")

        if not all([gemini_key, notion_token, idea_db_id, content_db_id]):
            missing = []
            if not gemini_key:
                missing.append("GEMINI_API_KEY")
            if not notion_token:
                missing.append("NOTION_TOKEN")
            if not idea_db_id:
                missing.append("NOTION_IDEA_DB_ID")
            if not content_db_id:
                missing.append("NOTION_CONTENT_DB_ID")
            raise EnvironmentError(
                f"Missing required environment variables: {', '.join(missing)}. "
                "Make sure these are set in your .env file."
            )

        logger.info("Environment variables validated successfully")

        # Initialize services with config
        self.ai_service = GeminiAdapter(
            api_key=gemini_key,
            model_name=self.config["ai"]["model"],
            temperature=self.config["ai"]["temperature"],
            max_tokens=self.config["ai"]["max_tokens"],
        )
        self.search_service = DuckDuckGoAdapter(
            max_results=self.config["search"]["max_results"],
            search_template=self.config["search"]["search_template"],
            context_max_chars=self.config["search"]["context_max_chars"],
        )
        self.notion_adapter = NotionAdapter(
            api_key=notion_token, idea_db_id=idea_db_id, content_db_id=content_db_id
        )

        # Initialize use cases
        self.generate_briefs_uc = GenerateBriefsUseCase(
            self.ai_service, self.search_service
        )
        self.save_briefs_uc = SaveBriefsToNotionUseCase(self.notion_adapter)
        self.get_approved_uc = GetApprovedBriefsUseCase(self.notion_adapter)
        self.write_report_uc = WriteStrategyReportUseCase(self.ai_service)
        self.save_report_uc = SaveReportToNotionUseCase(self.notion_adapter)
        self.mark_processed_uc = MarkBriefProcessedUseCase(self.notion_adapter)

        # Thread management
        self.threads = []
        self.stop_event = threading.Event()

        # Advanced features
        self.cache = {}
        self.last_request_times = []
        self.last_backup_time = datetime.now()

        # Initialize cache directory
        if self.config["advanced"]["caching"]["enabled"]:
            cache_dir_str = self.config["advanced"]["caching"]["cache_dir"]
            # Remove ./ prefix if present
            cache_dir_str = cache_dir_str.lstrip("./")
            cache_dir = BASE_DIR / cache_dir_str
            cache_dir.mkdir(parents=True, exist_ok=True)
            self._load_cache()

        # Initialize backup directory
        if self.config["advanced"]["backup"]["enabled"]:
            backup_dir_str = self.config["advanced"]["backup"]["backup_dir"]
            # Remove ./ prefix if present
            backup_dir_str = backup_dir_str.lstrip("./")
            backup_dir = BASE_DIR / backup_dir_str
            backup_dir.mkdir(parents=True, exist_ok=True)

        logger.info(
            f"Intelligence Scheduler initialized with config from {config_file}"
        )

    def load_industries(self):
        """Load industries from config file."""
        config_file = BASE_DIR / self.config["industries"]["config_file"]
        try:
            with open(config_file, "r") as f:
                industries = [
                    line.strip()
                    for line in f
                    if line.strip() and not line.startswith("#")
                ]
            logger.info(f"Loaded {len(industries)} industries from {config_file}")
            return industries
        except FileNotFoundError:
            logger.error(f"Config file {config_file} not found")
            return []
        except Exception as e:
            logger.error(f"Error loading industries: {e}")
            return []

    def generate_and_save_briefs(self, industry):
        """Generate briefs for an industry and save to Notion."""
        try:
            logger.info(f"Generating briefs for industry: {industry}")

            # Generate briefs
            briefs = self.generate_briefs_uc.execute(industry)

            # Save to Notion
            result = self.save_briefs_uc.execute(briefs)
            logger.info(f"Saved {len(briefs)} briefs to Notion: {result}")

            return briefs
        except Exception as e:
            logger.error(f"Error generating/saving briefs for {industry}: {e}")
            return []

    def process_approved_briefs(self):
        """Process approved briefs with concurrent processing and delays."""
        try:
            try:
                approved_briefs = self.get_approved_uc.execute()
            except AttributeError as e:
                if "'DatabasesEndpoint' object has no attribute 'query'" in str(e):
                    logger.error(
                        "Notion API error: The notion-client library may have compatibility issues. "
                        "Please ensure notion-client is properly installed and up to date."
                    )
                    return
                else:
                    raise

            if not approved_briefs:
                logger.debug("No approved briefs to process")
                return

            logger.info(f"Found {len(approved_briefs)} approved briefs to process")

            # Apply concurrent processing limit
            max_concurrent = self.config["monitoring"]["max_concurrent_reports"]
            delay_between_reports = self.config["monitoring"][
                "report_generation_delay_seconds"
            ]

            # Process in batches to respect concurrent limit
            for i in range(0, len(approved_briefs), max_concurrent):
                batch = approved_briefs[i : i + max_concurrent]
                logger.info(
                    f"Processing batch {i//max_concurrent + 1} with {len(batch)} briefs"
                )

                for j, brief in enumerate(batch):
                    try:
                        # Write strategy report
                        logger.info(f"Writing strategy report for: {brief['title']}")
                        report_body = self.write_report_uc.execute(
                            brief["title"], brief["summary"]
                        )

                        # Save report to Notion
                        logger.info(f"Saving report: {brief['title']}")
                        self.save_report_uc.execute(brief["title"], report_body)

                        # Mark brief as processed
                        logger.info(f"Marking brief as processed: {brief['id']}")
                        self.mark_processed_uc.execute(brief["id"])

                        logger.info(f"Successfully processed brief: {brief['title']}")

                        # Apply delay between reports (except for last in batch)
                        if j < len(batch) - 1 and delay_between_reports > 0:
                            logger.info(
                                f"Waiting {delay_between_reports} seconds before next report..."
                            )
                            time.sleep(delay_between_reports)

                    except Exception as e:
                        logger.error(f"Error processing brief {brief.get('title', 'Unknown')}: {e}", exc_info=True)
                        continue

                # Apply delay between batches if there are more batches
                if (
                    i + max_concurrent < len(approved_briefs)
                    and delay_between_reports > 0
                ):
                    logger.info(
                        f"Waiting {delay_between_reports} seconds before next batch..."
                    )
                    time.sleep(delay_between_reports)

        except Exception as e:
            logger.error(f"Error in process_approved_briefs: {e}", exc_info=True)

    def _check_rate_limit(self) -> bool:
        """Check if we're within rate limits."""
        if not self.config["advanced"]["rate_limiting"]["enabled"]:
            return True

        now = datetime.now()
        requests_per_minute = self.config["advanced"]["rate_limiting"][
            "requests_per_minute"
        ]
        burst_size = self.config["advanced"]["rate_limiting"]["burst_size"]

        # Remove requests older than 1 minute
        self.last_request_times = [
            req_time
            for req_time in self.last_request_times
            if now - req_time < timedelta(minutes=1)
        ]

        # Check if we're at the limit
        if len(self.last_request_times) >= requests_per_minute:
            return False

        # Check burst limit
        recent_requests = [
            req_time
            for req_time in self.last_request_times
            if now - req_time < timedelta(seconds=10)
        ]

        if len(recent_requests) >= burst_size:
            return False

        return True

    def _record_request(self):
        """Record a request for rate limiting."""
        if self.config["advanced"]["rate_limiting"]["enabled"]:
            self.last_request_times.append(datetime.now())

    def _get_cache_key(self, industry: str) -> str:
        """Generate cache key for industry."""
        return hashlib.md5(industry.encode()).hexdigest()

    def _load_cache(self):
        """Load cache from disk."""
        try:
            cache_dir_str = self.config["advanced"]["caching"]["cache_dir"].lstrip("./")
            cache_file = BASE_DIR / cache_dir_str / "cache.pkl"
            if cache_file.exists():
                with open(cache_file, "rb") as f:
                    self.cache = pickle.load(f)
                logger.info(f"Loaded {len(self.cache)} cached items")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}

    def _save_cache(self):
        """Save cache to disk."""
        try:
            cache_dir_str = self.config["advanced"]["caching"]["cache_dir"].lstrip("./")
            cache_file = BASE_DIR / cache_dir_str / "cache.pkl"
            with open(cache_file, "wb") as f:
                pickle.dump(self.cache, f)
        except Exception as e:
            logger.error(f"Error saving cache: {e}")

    def _get_cached_briefs(self, industry: str):
        """Get cached briefs for industry."""
        if not self.config["advanced"]["caching"]["enabled"]:
            return None

        cache_key = self._get_cache_key(industry)
        if cache_key in self.cache:
            cached_data = self.cache[cache_key]
            cache_time = cached_data["timestamp"]
            cache_duration = timedelta(
                hours=self.config["advanced"]["caching"]["cache_duration_hours"]
            )

            if datetime.now() - cache_time < cache_duration:
                logger.info(f"Using cached briefs for {industry}")
                return cached_data["briefs"]
            else:
                # Remove expired cache
                del self.cache[cache_key]

        return None

    def _cache_briefs(self, industry: str, briefs):
        """Cache briefs for industry."""
        if self.config["advanced"]["caching"]["enabled"]:
            cache_key = self._get_cache_key(industry)
            self.cache[cache_key] = {"briefs": briefs, "timestamp": datetime.now()}
            self._save_cache()

    def _perform_backup(self):
        """Perform backup of data."""
        if not self.config["advanced"]["backup"]["enabled"]:
            return

        backup_interval = timedelta(
            hours=self.config["advanced"]["backup"]["backup_interval_hours"]
        )
        if datetime.now() - self.last_backup_time < backup_interval:
            return

        try:
            backup_dir = Path(self.config["advanced"]["backup"]["backup_dir"])
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = backup_dir / f"backup_{timestamp}.json"

            backup_data = {
                "timestamp": datetime.now().isoformat(),
                "config": self.config,
                "cache": (
                    self.cache
                    if self.config["advanced"]["caching"]["enabled"]
                    else None
                ),
            }

            with open(backup_file, "w") as f:
                json.dump(backup_data, f, indent=2, default=str)

            self.last_backup_time = datetime.now()
            logger.info(f"Backup completed: {backup_file}")

            # Clean old backups (keep last 5)
            backups = sorted(backup_dir.glob("backup_*.json"))
            if len(backups) > 5:
                for old_backup in backups[:-5]:
                    old_backup.unlink()
                    logger.info(f"Removed old backup: {old_backup}")

        except Exception as e:
            logger.error(f"Error performing backup: {e}")

    def run_cycle(self):
        """Run one complete cycle of intelligence gathering."""
        logger.info("Starting intelligence cycle...")

        # Load industries
        industries = self.load_industries()
        if not industries:
            logger.error("No industries to process")
            return

        # Generate briefs for each industry
        total_briefs = 0
        delay = self.config["industries"]["delay_between_industries_seconds"]

        for industry in industries:
            briefs = self.generate_and_save_briefs(industry)
            total_briefs += len(briefs)
            # Configurable delay between industries
            if delay > 0:
                time.sleep(delay)

        logger.info(
            f"Generated {total_briefs} briefs across {len(industries)} industries"
        )

        # Process approved briefs if enabled
        if self.config["notion"]["auto_process_approved"]:
            self.process_approved_briefs()

        logger.info("Intelligence cycle completed")

    def run_scheduler(self):
        """Run the scheduler with separate threads for different frequencies."""
        interval = self.config["scheduler"]["interval_minutes"]
        check_interval = self.config["monitoring"]["check_approved_frequency_seconds"]

        logger.info("Starting automated scheduler:")
        logger.info(f"  - Brief generation interval: {interval} minutes")
        logger.info(f"  - Approved brief check interval: {check_interval} seconds")

        # Start thread for brief generation
        brief_thread = threading.Thread(target=self._brief_generation_loop, daemon=True)
        brief_thread.start()
        self.threads.append(brief_thread)

        # Start thread for approved brief processing
        approved_thread = threading.Thread(
            target=self._approved_processing_loop, daemon=True
        )
        approved_thread.start()
        self.threads.append(approved_thread)

        try:
            # Keep main thread alive
            while not self.stop_event.is_set():
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Scheduler stopped by user")
            self.stop_event.set()

        # Wait for threads to finish
        for thread in self.threads:
            thread.join(timeout=5)

    def _brief_generation_loop(self):
        """Separate loop for brief generation."""
        interval = self.config["scheduler"]["interval_minutes"]
        max_retries = self.config["scheduler"]["max_retries"]
        retry_delay = self.config["scheduler"]["retry_delay_seconds"]

        retry_count = 0
        while not self.stop_event.is_set():
            try:
                cycle_start = datetime.now()
                logger.info(f"Starting brief generation cycle at {cycle_start}")

                # Only run brief generation part
                industries = self.load_industries()
                if not industries:
                    logger.error("No industries to process")
                    time.sleep(interval * 60)
                    continue

                total_briefs = 0
                delay = self.config["industries"]["delay_between_industries_seconds"]

                for industry in industries:
                    # Check rate limit
                    if not self._check_rate_limit():
                        logger.warning("Rate limit exceeded, waiting...")
                        time.sleep(60)  # Wait 1 minute and retry
                        continue

                    # Check cache first
                    cached_briefs = self._get_cached_briefs(industry)
                    if cached_briefs:
                        total_briefs += len(cached_briefs)
                    else:
                        briefs = self.generate_and_save_briefs(industry)
                        total_briefs += len(briefs)
                        self._cache_briefs(industry, briefs)

                    self._record_request()

                    if delay > 0:
                        time.sleep(delay)

                # Perform backup if needed
                self._perform_backup()

                logger.info(
                    f"Generated {total_briefs} briefs across {len(industries)} industries"
                )

                cycle_end = datetime.now()
                cycle_duration = (cycle_end - cycle_start).total_seconds()
                logger.info(
                    f"Brief generation cycle completed in {cycle_duration:.2f} seconds"
                )

                # Reset retry count on successful cycle
                retry_count = 0

                # Calculate sleep time
                sleep_time = interval * 60 - cycle_duration
                if sleep_time > 0:
                    logger.info(
                        f"Brief generation sleeping for {sleep_time:.2f} seconds..."
                    )
                    # Sleep in small increments to check stop_event
                    for _ in range(int(sleep_time)):
                        if self.stop_event.is_set():
                            break
                        time.sleep(1)
                else:
                    logger.warning(
                        "Brief generation took longer than interval, starting next cycle immediately"
                    )

            except Exception as e:
                retry_count += 1
                logger.error(
                    f"Error in brief generation cycle (attempt {retry_count}/{max_retries}): {e}"
                )

                if retry_count >= max_retries:
                    logger.error(
                        f"Max retries ({max_retries}) exceeded for brief generation. Stopping this thread."
                    )
                    break

                logger.info(f"Waiting {retry_delay} seconds before retry...")
                for _ in range(retry_delay):
                    if self.stop_event.is_set():
                        break
                    time.sleep(1)

    def _approved_processing_loop(self):
        """Separate loop for approved brief processing."""
        check_interval = self.config["monitoring"]["check_approved_frequency_seconds"]
        max_retries = self.config["scheduler"]["max_retries"]
        retry_delay = self.config["scheduler"]["retry_delay_seconds"]

        retry_count = 0
        while not self.stop_event.is_set():
            try:
                logger.info("Checking for approved briefs...")

                if self.config["notion"]["auto_process_approved"]:
                    self.process_approved_briefs()
                else:
                    logger.info("Auto-processing of approved briefs is disabled")

                # Reset retry count on successful cycle
                retry_count = 0

                # Sleep for check interval (in small increments to check stop_event)
                logger.info(
                    f"Approved brief processing sleeping for {check_interval} seconds..."
                )
                for _ in range(check_interval):
                    if self.stop_event.is_set():
                        break
                    time.sleep(1)

            except Exception as e:
                retry_count += 1
                logger.error(
                    f"Error in approved brief processing (attempt {retry_count}/{max_retries}): {e}"
                )

                if retry_count >= max_retries:
                    logger.error(
                        f"Max retries ({max_retries}) exceeded for approved brief processing. Stopping this thread."
                    )
                    break

                logger.info(f"Waiting {retry_delay} seconds before retry...")
                for _ in range(retry_delay):
                    if self.stop_event.is_set():
                        break
                    time.sleep(1)


def main():
    """Main entry point."""
    logger.info("Starting Competitive Intelligence Scheduler")

    try:
        scheduler = IntelligenceScheduler()

        # Run scheduler using config settings
        scheduler.run_scheduler()

    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
