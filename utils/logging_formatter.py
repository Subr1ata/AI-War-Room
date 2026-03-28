"""Utility module for WCAG-compliant colored logging with formal icon system."""

import logging


class Colors:
    """ANSI color codes for terminal output."""

    RESET = "\033[0m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    BOLD = "\033[1m"


class ColoredFormatter(logging.Formatter):
    """WCAG-compliant formatter with clear, concise output and formal icon system."""

    def __init__(
        self,
        show_timestamps: bool = False,
        mode: str = "scheduler",
        config: dict = None,
    ):
        """Initialize the formatter.

        Args:
            show_timestamps: Whether to show timestamps in output
            mode: "scheduler" or "main" to determine message filtering
            config: Configuration dictionary to read actual values from
        """
        super().__init__()
        self.show_timestamps = show_timestamps
        self.mode = mode
        self.config = config or {}

        # High contrast colors for accessibility - each icon type has its own color
        self.colors = {
            "DEBUG": Colors.CYAN,
            "INFO": Colors.GREEN,
            "WARNING": Colors.YELLOW,
            "ERROR": Colors.RED,
            "CRITICAL": Colors.RED + Colors.BOLD,
            # Icon-specific colors
            "action": Colors.GREEN,
            "ongoing": Colors.BLUE,
            "completed": Colors.CYAN,
            "output": Colors.MAGENTA,
            "variable": Colors.WHITE,
            "error": Colors.RED,
            "warning": Colors.YELLOW,
        }

        # Formal icon system for different message types
        self.icons = {
            "action": "..",  # Action or event log
            "ongoing": "++",  # Ongoing action or process
            "completed": "--",  # Completed action that was ongoing
            "output": ">>",  # Calculated output or result
            "variable": "{}",  # Variable or value dumps - format with value inside
            "error": "$$",  # Error or failure
            "warning": "??",  # Warning or attention needed
        }

        # Track ongoing actions to auto-complete them
        self.ongoing_actions = set()

    def format(self, record: logging.LogRecord) -> str:
        """Format a log record with WCAG-compliant output."""
        # WCAG compliance: clear, simple language
        message = record.getMessage()

        # Filter out verbose/technical messages completely
        if any(
            skip in message
            for skip in [
                "response:",
                "HTTP Request:",
                "Error in engine yahoo:",
                "Message:",
                "Arguments:",
                "Call stack:",
                "Traceback",
            ]
        ):
            # Return empty string to prevent logging errors
            return ""

        # Apply formal icon system
        formatted_message = self._format_message(message)

        # Don't log empty messages
        if not formatted_message or not formatted_message.strip():
            return ""

        # Determine icon type for color selection
        icon_type = self._get_icon_type(formatted_message)
        color = self.colors.get(icon_type, self.colors.get(record.levelname, ""))

        # Format the message
        if self.show_timestamps:
            timestamp = self.formatTime(record, "%H:%M:%S")
            formatted = f"{color}[{timestamp}] {formatted_message}{Colors.RESET}"
        else:
            formatted = f"{color}{formatted_message}{Colors.RESET}"

        return formatted

    def _get_icon_type(self, message: str) -> str:
        """Determine the icon type based on message content."""
        if message.startswith("++"):
            return "action"
        elif message.startswith("!!"):
            return "ongoing"
        elif message.startswith(".."):
            return "completed"
        elif message.startswith(">>"):
            return "output"
        elif message.startswith("$$"):
            return "error"
        elif message.startswith("??"):
            return "warning"
        elif message.startswith("{"):
            return "variable"
        else:
            return "INFO"  # Default fallback

    def _format_message(self, message: str) -> str:
        """Format message based on current mode."""
        if self.mode == "scheduler":
            return self._format_scheduler_message(message)
        elif self.mode == "main":
            return self._format_main_message(message)
        else:
            return message  # Fallback to original message

    def _format_scheduler_message(self, message: str) -> str:
        """Format scheduler-specific messages."""
        # Action or event log
        if "Starting Competitive Intelligence Scheduler" in message:
            return f"{self.icons['action']} Scheduler started"
        elif "Intelligence Scheduler initialized with config from" in message:
            return f"{self.icons['action']} Configuration loaded"

        # Variable or value dumps - read from actual config, not hardcoded
        elif "Brief generation interval:" in message:
            interval = self.config.get("scheduler", {}).get("interval_minutes", 60)
            return f"{{brief generation}}: every {interval} minutes"
        elif "Approved brief check interval:" in message:
            # This is typically 60 seconds for approval checks
            return "{approval checks}: every minute"
        elif "Starting automated scheduler:" in message:
            multi_threaded = self.config.get("scheduler", {}).get("enabled", True)
            return f"{{multi-threaded}}: {'yes' if multi_threaded else 'no'}"
        elif "AFC is enabled with max remote calls:" in message:
            return "{rate limiting}: yes"
        elif "Loaded " in message and " industries from industries.txt" in message:
            industries = message.split("Loaded ")[1].split(" ")[0]
            return f"{{industries}} ({industries})"
        elif "Loaded " in message and " cached items" in message:
            items = message.split("Loaded ")[1].split(" ")[0]
            return f"{{cached items}} ({items})"
        elif "Using cached briefs for" in message:
            industry = message.split("for ")[1]
            return f"{{cached industry}} [{industry}]"

        # Ongoing action or process (clear start/end pairs)
        elif "Starting brief generation cycle at" in message:
            self.ongoing_actions.add("brief_generation")
            return f"{self.icons['ongoing']} Brief generation started"
        elif "Checking for approved briefs..." in message:
            self.ongoing_actions.add("checking_approvals")
            return f"{self.icons['ongoing']} Approval check started"
        elif "Generating briefs for industry:" in message:
            industry = message.split(": ")[1]
            self.ongoing_actions.add(f"processing_{industry}")
            return f"{self.icons['ongoing']} Processing {industry}"

        # Completed action that was ongoing (logical completion)
        elif "No approved briefs to process" in message:
            if "checking_approvals" in self.ongoing_actions:
                self.ongoing_actions.discard("checking_approvals")
                return f"{self.icons['completed']} Approval check completed"
            else:
                return f"{self.icons['completed']} No approvals found"
        elif "Approved brief processing sleeping for" in message:
            if "checking_approvals" in self.ongoing_actions:
                self.ongoing_actions.discard("checking_approvals")
            return f"{self.icons['output']} Next approval check: 1 minute"
        elif "Error generating/saving briefs" in message:
            # Auto-complete ongoing actions on error and show full error
            for action in list(self.ongoing_actions):
                if "processing" in action:
                    self.ongoing_actions.discard(action)
                    industry = action.replace("processing_", "")
                    return (
                        f"{self.icons['error']} Processing {industry} failed: {message}"
                    )
                elif "brief_generation" in action:
                    self.ongoing_actions.discard(action)
                    return f"{self.icons['error']} Brief generation failed: {message}"
            return f"{self.icons['error']} {message}"

        # General error handling - catch all error messages with full details
        elif any(
            error_word in message.lower()
            for error_word in ["error", "failed", "exception", "traceback"]
        ):
            return f"{self.icons['error']} {message}"

        # Network/connectivity errors - show full error
        elif any(
            net_error in message.lower()
            for net_error in ["connecterror", "connection", "timeout", "network"]
        ):
            return f"{self.icons['error']} Network error: {message}"

        # API quota/rate limit errors - show full error
        elif any(
            api_error in message.lower()
            for api_error in ["quota", "rate limit", "429", "resource_exhausted"]
        ):
            return f"{self.icons['error']} API limit: {message}"

        return message  # Fallback to original message

    def _format_main_message(self, message: str) -> str:
        """Format main.py-specific messages."""
        # Action or event log
        if "Starting Competitive Intelligence War Room MCP Server" in message:
            return f"{self.icons['action']} MCP server ready"
        elif "MCP Server is running and waiting for connections" in message:
            return f"{self.icons['ongoing']} Waiting for connections"

        # Skip tool list items
        elif "Available tools:" in message or message.strip().startswith("-"):
            return ""

        return message  # Fallback to original message


def setup_colored_logging(
    show_timestamps: bool = False, mode: str = "scheduler", config: dict = None
) -> None:
    """Setup colored logging for the application.

    Args:
        show_timestamps: Whether to show timestamps in output
        mode: "scheduler" or "main" to determine message formatting
        config: Configuration dictionary to read actual values from
    """

    # Apply colored formatter ONLY to console handlers
    for handler in logging.getLogger().handlers:
        if isinstance(handler, logging.StreamHandler) and not isinstance(
            handler, logging.FileHandler
        ):
            # Console gets colored, simplified output
            handler.setFormatter(ColoredFormatter(show_timestamps, mode, config))
            # Add filter to remove empty messages
            handler.addFilter(
                lambda record: getattr(record, "msg", "") and record.msg.strip()
            )
        # File handlers keep their original plain text formatter - DO NOT TOUCH
