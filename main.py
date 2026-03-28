"""Composition root exposing the Competitive Intelligence War Room via standard MCP."""

import os
import json
import logging
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

# Import shared logging utilities
from utils.logging_formatter import setup_colored_logging

from infrastructure.ai_adapter import GeminiAdapter
from infrastructure.notion_adapter import NotionAdapter
from infrastructure.search_adapter import DuckDuckGoAdapter
from application.use_cases import (
    GenerateBriefsUseCase,
    SaveBriefsToNotionUseCase,
    GetApprovedBriefsUseCase,
    WriteStrategyReportUseCase,
    SaveReportToNotionUseCase,
    MarkBriefProcessedUseCase,
)


def create_mcp_server() -> FastMCP:
    """Configures and returns the FastMCP server."""
    # Configure logging with colors and optional timestamps
    show_timestamps = os.getenv("SHOW_TIMESTAMPS", "false").lower() == "true"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler()],
        force=True,
    )

    # Apply shared colored formatter
    setup_colored_logging(show_timestamps, mode="main")

    logger = logging.getLogger(__name__)

    load_dotenv()
    gemini_key = os.getenv("GEMINI_API_KEY")
    notion_token = os.getenv("NOTION_TOKEN")
    idea_db_id = os.getenv("NOTION_IDEA_DB_ID")
    content_db_id = os.getenv("NOTION_CONTENT_DB_ID")

    if not all([gemini_key, notion_token, idea_db_id, content_db_id]):
        raise EnvironmentError("Missing required environment variables in .env file.")

    logger.info("Starting Competitive Intelligence War Room MCP Server")
    logger.info("Available tools:")
    logger.info("  - generate_intel_briefs")
    logger.info("  - save_briefs_to_notion")
    logger.info("  - get_approved_briefs")
    logger.info("  - write_strategy_report")
    logger.info("  - save_report_to_notion")
    logger.info("  - mark_brief_processed")

    # Initialize Adapters (Infrastructure)
    ai_service = GeminiAdapter(api_key=gemini_key)
    search_service = DuckDuckGoAdapter()
    notion_adapter = NotionAdapter(
        api_key=notion_token, idea_db_id=idea_db_id, content_db_id=content_db_id
    )

    # Initialize Use Cases (Application)
    generate_briefs_uc = GenerateBriefsUseCase(ai_service, search_service)
    save_briefs_uc = SaveBriefsToNotionUseCase(notion_adapter)
    get_approved_uc = GetApprovedBriefsUseCase(notion_adapter)
    write_report_uc = WriteStrategyReportUseCase(ai_service)
    save_report_uc = SaveReportToNotionUseCase(notion_adapter)
    mark_processed_uc = MarkBriefProcessedUseCase(notion_adapter)

    # Initialize Server
    mcp = FastMCP("CompetitiveIntelligenceWarRoom")

    @mcp.tool()
    def generate_intel_briefs(industry: str) -> str:
        """Generates 3 intelligence briefs for a given industry."""
        result = generate_briefs_uc.execute(industry)
        return json.dumps(result, indent=2)

    @mcp.tool()
    def save_briefs_to_notion(briefs_data: list) -> str:
        """Saves generated briefs to Notion Intel Inbox database."""
        return save_briefs_uc.execute(briefs_data)

    @mcp.tool()
    def get_approved_briefs_from_notion() -> str:
        """Retrieves approved briefs from Notion Intel Inbox."""
        result = get_approved_uc.execute()
        return json.dumps(result, indent=2)

    @mcp.tool()
    def write_strategy_report(title: str, summary: str) -> str:
        """Drafts a full 500-word strategy report based on an approved brief."""
        return write_report_uc.execute(title, summary)

    @mcp.tool()
    def save_report_to_notion(title: str, body_text: str) -> str:
        """Saves final strategy report to Notion Strategy War Room database."""
        return save_report_uc.execute(title, body_text)

    @mcp.tool()
    def mark_brief_processed(brief_id: str) -> str:
        """Marks a brief as processed in Notion to prevent duplicates."""
        return mark_processed_uc.execute(brief_id)

    return mcp


if __name__ == "__main__":
    server = create_mcp_server()
    logging.getLogger().info("MCP Server is running and waiting for connections...")
    server.run()
