"""Domain models for the Competitive Intelligence War Room."""

import dataclasses
from enum import Enum
from typing import Optional


class BriefStatus(str, Enum):
    """Domain states for an intelligence brief."""

    PENDING = "Pending"
    APPROVED = "Approved"
    PROCESSED = "Processed"


@dataclasses.dataclass
class IntelBrief:
    """Represents a potential market threat or competitor move.

    Attributes:
        title: The headline of the intelligence brief.
        summary: A short description of the threat/opportunity.
        status: The current approval state ('Pending' or 'Approved').
        id: The unique identifier (e.g., Notion page ID).
    """

    title: str
    summary: str
    status: BriefStatus = BriefStatus.PENDING
    id: Optional[str] = None

    def __post_init__(self) -> None:
        """Validates domain invariants upon instantiation and sanitizes data."""
        self.title = self.title.strip()
        self.summary = self.summary.strip()
        if not self.title:
            raise ValueError("IntelBrief title cannot be empty.")
        if not self.summary:
            raise ValueError("IntelBrief summary cannot be empty.")


@dataclasses.dataclass
class StrategyReport:
    """Represents the finalized, AI-generated strategic counter-measure.

    Attributes:
        title: The headline of the strategy report.
        body_text: The full generated strategic analysis.
    """

    title: str
    body_text: str

    def __post_init__(self) -> None:
        """Validates domain invariants upon instantiation and sanitizes data."""
        self.title = self.title.strip()
        self.body_text = self.body_text.strip()
        if not self.title:
            raise ValueError("StrategyReport title cannot be empty.")
        if not self.body_text:
            raise ValueError("StrategyReport body_text cannot be empty.")
