"""Abstract interfaces (ports) for external dependencies."""

import abc
from typing import List
from domain.models import IntelBrief, StrategyReport


class BriefRepository(abc.ABC):
    """Interface for managing IntelBrief persistence."""

    @abc.abstractmethod
    def save_brief(self, brief: IntelBrief) -> None:
        """Saves a new intel brief to the database."""
        pass

    @abc.abstractmethod
    def get_approved_briefs(self) -> List[IntelBrief]:
        """Retrieves all briefs marked as 'Approved'."""
        pass

    @abc.abstractmethod
    def mark_brief_as_processed(self, brief_id: str) -> None:
        """Updates a brief's status to prevent duplicate processing."""
        pass


class ReportRepository(abc.ABC):
    """Interface for managing StrategyReport persistence."""

    @abc.abstractmethod
    def save_report(self, report: StrategyReport) -> None:
        """Saves a completed strategy report to the database."""
        pass


class IntelligenceSource(abc.ABC):
    """Interface for retrieving real-time market data from external sources."""

    @abc.abstractmethod
    def fetch_latest_news(self, industry: str) -> str:
        """Retrieves the latest news and developments for a given industry."""
        pass


class AIService(abc.ABC):
    """Interface for artificial intelligence text generation."""

    @abc.abstractmethod
    def generate_briefs(self, industry: str, context: str) -> List[IntelBrief]:
        """Generates a list of competitor/market intelligence briefs based on real-world context."""
        pass

    @abc.abstractmethod
    def write_report(self, brief: IntelBrief) -> StrategyReport:
        """Drafts a full strategy report based on an approved brief."""
        pass
