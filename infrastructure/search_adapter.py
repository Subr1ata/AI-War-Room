"""Infrastructure adapter for retrieving real-time web intelligence."""

from ddgs import DDGS
from domain.ports import IntelligenceSource


class DuckDuckGoAdapter(IntelligenceSource):
    """Adapter for searching the web using DuckDuckGo."""

    def __init__(
        self,
        max_results: int = 5,
        search_template: str = "{industry} market competitor trends news",
        context_max_chars: int = 2000,
    ):
        """Initializes the DuckDuckGo search adapter.

        Args:
            max_results: Maximum number of search results to fetch.
            search_template: Template for search queries with {industry} placeholder.
            context_max_chars: Maximum character limit for context string.
        """
        self.max_results = max_results
        self.search_template = search_template
        self.context_max_chars = context_max_chars

    def fetch_latest_news(self, industry: str) -> str:
        """Fetches the top recent news articles for the industry to ground the AI."""
        try:
            query = self.search_template.format(industry=industry)
            results = DDGS().news(query, max_results=self.max_results)
            if not results:
                return "No recent news found."

            # Aggregate headlines and snippets into a single context string
            context_blocks = []
            for item in results:
                title = item.get("title", "")
                body = item.get("body", "")
                date = item.get("date", "")
                context_blocks.append(f"[{date}] {title}: {body}")

            context = "\n\n".join(context_blocks)

            # Truncate if exceeds max characters
            if len(context) > self.context_max_chars:
                context = context[: self.context_max_chars] + "..."

            return context
        except Exception as e:
            # Fallback gracefully if search fails to prevent MCP server crash
            return f"Failed to retrieve live data. Proceed with general knowledge. Error: {e}"
