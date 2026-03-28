"""Infrastructure adapter for interacting with the Notion API."""

import logging
from typing import List

from notion_client import Client

from domain.models import IntelBrief, StrategyReport, BriefStatus
from domain.ports import BriefRepository, ReportRepository

logger = logging.getLogger(__name__)


class NotionAdapter(BriefRepository, ReportRepository):
    """Adapter for interacting with Notion databases."""

    MAX_CHARS_PER_BLOCK = 2000
    MAX_BLOCKS_PER_REQUEST = 100

    def __init__(self, api_key: str, idea_db_id: str, content_db_id: str):
        """Initializes the Notion client.

        Args:
            api_key: The Notion integration token.
            idea_db_id: The ID of the Intel Inbox database.
            content_db_id: The ID of the Strategy War Room database.
        """
        self._client = Client(auth=api_key)
        self._api_key = api_key
        self._idea_db_id = idea_db_id
        self._content_db_id = content_db_id

    def save_brief(self, brief: IntelBrief) -> None:
        """Saves a pitched brief to the Notion Intel Inbox database."""
        try:
            self._client.pages.create(
                parent={"database_id": self._idea_db_id},
                properties={
                    "Name": {"title": [{"text": {"content": brief.title}}]},
                    "Summary": {"rich_text": [{"text": {"content": brief.summary}}]},
                    "Status": {"select": {"name": brief.status.value}},
                },
            )
        except Exception as e:
            logger.error(f"Failed to save brief to Notion: {e}")
            raise

    def _query_database_pages(self, start_cursor=None):
        """Query Notion database with compatibility fallback."""
        base_query = {
            "filter": {"property": "Status", "select": {"equals": "Approved"}},
            "page_size": 100,
        }
        if start_cursor:
            base_query["start_cursor"] = start_cursor

        if hasattr(self._client.databases, "query"):
            return self._client.databases.query(database_id=self._idea_db_id, **base_query)

        # Fallback for older notion-client where query is unavailable
        import httpx

        url = f"https://api.notion.com/v1/databases/{self._idea_db_id}/query"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Notion-Version": "2022-06-28",
            "Content-Type": "application/json",
        }
        resp = httpx.post(url, headers=headers, json=base_query, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def get_approved_briefs(self) -> List[IntelBrief]:
        """Queries Notion for briefs marked as 'Approved' using safe pagination."""
        approved_briefs = []
        has_more = True
        next_cursor = None

        try:
            while has_more:
                response = self._query_database_pages(next_cursor)

                for page in response.get("results", []):
                    try:
                        title = page["properties"]["Name"]["title"][0]["text"]["content"]
                        summary = page["properties"]["Summary"]["rich_text"][0]["text"]["content"]
                        status_str = page["properties"]["Status"]["select"]["name"]
                        page_id = page["id"]

                        # Convert string status to enum
                        try:
                            status_enum = BriefStatus(status_str)
                        except ValueError:
                            logger.warning(f"Unknown status '{status_str}', defaulting to APPROVED")
                            status_enum = BriefStatus.APPROVED

                        approved_briefs.append(
                            IntelBrief(
                                title=title, summary=summary, status=status_enum, id=page_id
                            )
                        )
                    except (KeyError, IndexError) as e:
                        # Skip poorly formatted rows
                        logger.debug(f"Skipping malformed database entry: {e}")
                        continue

                has_more = response.get("has_more", False)
                next_cursor = response.get("next_cursor")

        except Exception as e:
            logger.error(f"Failed to query approved briefs from Notion: {e}")
            raise

        return approved_briefs

    def mark_brief_as_processed(self, brief_id: str) -> None:
        """Updates the status of a brief in Notion to 'Processed'."""
        try:
            self._client.pages.update(
                page_id=brief_id,
                properties={"Status": {"select": {"name": BriefStatus.PROCESSED.value}}},
            )
        except Exception as e:
            logger.error(f"Failed to mark brief {brief_id} as processed: {e}")
            raise

    def _create_paragraph_blocks(self, text: str) -> List[dict]:
        """Converts raw text into Notion paragraph blocks, respecting Notion character limits."""
        blocks = []
        for paragraph in text.split("\n\n"):
            if not paragraph.strip():
                continue

            # Safely paginate long paragraphs to prevent API rejection
            chunks = [
                paragraph[i : i + self.MAX_CHARS_PER_BLOCK]
                for i in range(0, len(paragraph), self.MAX_CHARS_PER_BLOCK)
            ]
            for chunk in chunks:
                blocks.append(
                    {
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {"rich_text": [{"text": {"content": chunk}}]},
                    }
                )
        return blocks

    def save_report(self, report: StrategyReport) -> None:
        """Saves a final strategy report to the Notion Strategy War Room database."""
        try:
            children_blocks = self._create_paragraph_blocks(report.body_text)

            # Create the page with the first batch of blocks up to the limit
            created_page = self._client.pages.create(
                parent={"database_id": self._content_db_id},
                properties={
                    "Article Title": {"title": [{"text": {"content": report.title}}]},
                },
                children=children_blocks[: self.MAX_BLOCKS_PER_REQUEST],
            )

            # Append remaining blocks in batches to respect Notion rate limits
            page_id = created_page["id"]
            for i in range(
                self.MAX_BLOCKS_PER_REQUEST,
                len(children_blocks),
                self.MAX_BLOCKS_PER_REQUEST,
            ):
                self._client.blocks.children.append(
                    block_id=page_id,
                    children=children_blocks[i : i + self.MAX_BLOCKS_PER_REQUEST],
                )
        except Exception as e:
            logger.error(f"Failed to save report to Notion: {e}")
            raise
