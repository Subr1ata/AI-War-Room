"""Application use cases orchestrating the domain logic."""

from typing import List, Dict, Any
from domain.ports import (
    BriefRepository,
    ReportRepository,
    AIService,
    IntelligenceSource,
)
from domain.models import IntelBrief, StrategyReport, BriefStatus


class GenerateBriefsUseCase:
    """Use case for generating intelligence briefs grounded in real-time data."""

    def __init__(
        self, ai_service: AIService, search_source: IntelligenceSource
    ) -> None:
        self._ai_service = ai_service
        self._search_source = search_source

    def execute(self, industry: str) -> List[Dict[str, Any]]:
        """Executes the brief generation pipeline.

        Args:
            industry: The target industry to analyze.

        Returns:
            A list of dictionaries containing generated brief data.
        """
        live_context = self._search_source.fetch_latest_news(industry)
        briefs = self._ai_service.generate_briefs(
            industry=industry, context=live_context
        )

        return [
            {"title": b.title, "summary": b.summary, "status": b.status.value}
            for b in briefs
        ]


class SaveBriefsToNotionUseCase:
    """Use case for persisting generated briefs to Notion."""

    def __init__(self, brief_repo: BriefRepository) -> None:
        self._brief_repo = brief_repo

    def execute(self, briefs_data: List[Dict[str, Any]]) -> str:
        """Saves a list of brief payloads to the repository.

        Args:
            briefs_data: A list of dictionaries representing briefs.

        Returns:
            A success message containing the count of saved briefs.
        """
        count = 0
        for brief in briefs_data:
            intel_brief = IntelBrief(
                title=brief.get("title", "Untitled Intelligence"),
                summary=brief.get("summary", "No summary provided by AI."),
                status=BriefStatus(brief.get("status", BriefStatus.PENDING.value)),
            )
            self._brief_repo.save_brief(intel_brief)
            count += 1

        return f"Successfully saved {count} briefs to Notion Intel Inbox."


class GetApprovedBriefsUseCase:
    """Use case for retrieving approved briefs."""

    def __init__(self, brief_repo: BriefRepository) -> None:
        self._brief_repo = brief_repo

    def execute(self) -> List[Dict[str, Any]]:
        """Retrieves all approved briefs.

        Returns:
            A list of dictionaries representing approved briefs.
        """
        approved_briefs = self._brief_repo.get_approved_briefs()
        return [
            {"title": b.title, "summary": b.summary, "id": b.id}
            for b in approved_briefs
        ]


class WriteStrategyReportUseCase:
    """Use case for expanding a brief into a full strategy report."""

    def __init__(self, ai_service: AIService) -> None:
        self._ai_service = ai_service

    def execute(self, title: str, summary: str) -> str:
        """Generates a strategy report from an approved brief.

        Args:
            title: The brief's title.
            summary: The brief's summary.

        Returns:
            The body text of the strategy report.
        """
        brief = IntelBrief(title=title, summary=summary, status=BriefStatus.APPROVED)
        strategy_report = self._ai_service.write_report(brief)
        return strategy_report.body_text


class SaveReportToNotionUseCase:
    """Use case for persisting final strategy reports to Notion."""

    def __init__(self, report_repo: ReportRepository):
        self._report_repo = report_repo

    def execute(self, title: str, body_text: str) -> str:
        report = StrategyReport(title=title, body_text=body_text)
        self._report_repo.save_report(report)
        return (
            f"Successfully saved strategy report '{title}' to Notion Strategy War Room."
        )


class MarkBriefProcessedUseCase:
    """Use case for updating brief status to prevent duplicate work."""

    def __init__(self, brief_repo: BriefRepository):
        self._brief_repo = brief_repo

    def execute(self, brief_id: str) -> str:
        self._brief_repo.mark_brief_as_processed(brief_id)
        return f"Successfully marked brief {brief_id} as processed."
