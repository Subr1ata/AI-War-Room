"""Infrastructure adapter for Google Gemini AI."""

import json
import logging
import textwrap
import time
from typing import List

import google.genai as genai

from domain.models import IntelBrief, StrategyReport
from domain.ports import AIService

logger = logging.getLogger(__name__)


class GeminiAdapter(AIService):
    """Adapter for generating content using the Gemini API."""

    MAX_RETRIES = 3
    INITIAL_BACKOFF = 2  # seconds

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-2.5-flash",
        temperature: float = 0.7,
        max_tokens: int = 1000,
    ):
        """Initializes the Gemini client.

        Args:
            api_key: The Google Gemini API key.
            model_name: The specific Gemini model to use.
            temperature: The temperature for generation (0.0-1.0).
            max_tokens: Maximum tokens for generation.
        """
        self._client = genai.Client(api_key=api_key)
        self.model_name = model_name
        self.temperature = temperature
        self.max_tokens = max_tokens

    def _call_with_retry(self, func, *args, **kwargs):
        """Calls a function with exponential backoff retry logic.
        
        Args:
            func: The function to call.
            *args: Positional arguments to pass to the function.
            **kwargs: Keyword arguments to pass to the function.
            
        Returns:
            The result of the function call.
            
        Raises:
            The last exception if all retries are exhausted.
        """
        backoff = self.INITIAL_BACKOFF
        last_exception = None
        
        for attempt in range(self.MAX_RETRIES + 1):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                error_str = str(e)
                # Check for rate limiting or service unavailable errors
                is_transient = any([
                    "503" in error_str,
                    "429" in error_str,
                    "UNAVAILABLE" in error_str.upper(),
                    "TOO_MANY_REQUESTS" in error_str.upper(),
                    "RESOURCE_EXHAUSTED" in error_str.upper(),
                    "high demand" in error_str.lower(),
                ])
                
                if is_transient and attempt < self.MAX_RETRIES:
                    last_exception = e
                    logger.warning(
                        f"Gemini API rate limited/unavailable (attempt {attempt + 1}/{self.MAX_RETRIES}). "
                        f"Retrying in {backoff} seconds... Error: {error_str[:100]}"
                    )
                    time.sleep(backoff)
                    backoff *= 2  # Exponential backoff
                else:
                    # For non-transient errors or final attempt, fail immediately
                    raise
        
        # If we get here, all retries were exhausted
        if last_exception:
            raise last_exception
        raise RuntimeError("Unexpected error in retry logic")

    def generate_briefs(self, industry: str, context: str) -> List[IntelBrief]:
        """Generates intelligence briefs using Gemini grounded in real-world context.

        Args:
            industry: The market or industry to analyze.
            context: Real-time news or data scraped from the web.

        Returns:
            A list of IntelBrief domain models.
        """
        prompt = textwrap.dedent(f"""
            Act as a cutthroat corporate intelligence analyst. Analyze the following real-time news 
            context for the {industry} industry:

            <context>
            {context}
            </context>

            Based strictly on this live data, identify 3 emerging competitor threats or market disruptions. 
            If the context is insufficient, extrapolate highly plausible threats based on current trends. 
            Return a JSON array where each object has strictly two keys: 'title' (the threat name) and 'summary' (brief description of the risk).
        """).strip()

        def _generate():
            return self._client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "temperature": self.temperature,
                    "max_output_tokens": self.max_tokens,
                },
            )

        try:
            response = self._call_with_retry(_generate)
        except Exception as e:
            logger.error(f"Failed to generate briefs after all retries: {e}")
            # Return a fallback brief
            return [
                IntelBrief(
                    title="Market Intelligence Brief",
                    summary="Analysis service temporarily unavailable. Please try again later.",
                )
            ]

        try:
            # Parse the response text - handle various response formats
            response_text = response.text.strip()

            # Try to parse as JSON first
            try:
                parsed_data = json.loads(response_text)
            except json.JSONDecodeError:
                # If not valid JSON, the response might be already parsed or truncated
                if hasattr(response, "candidates") and response.candidates:
                    try:
                        parsed_data = response.candidates[0].content.parts[0].text
                        parsed_data = json.loads(parsed_data)
                    except (json.JSONDecodeError, AttributeError):
                        parsed_data = None
                else:
                    parsed_data = None

                # If still no valid JSON, try to extract JSON from the text
                if parsed_data is None:
                    import re

                    # Look for JSON array pattern
                    json_match = re.search(r"\[.*\]", response_text, re.DOTALL)
                    if json_match:
                        json_str = json_match.group()
                        try:
                            # Try to fix common JSON issues
                            json_str = json_str.replace('\n', ' ').replace('\r', ' ')
                            # Remove trailing commas before closing brackets/braces
                            json_str = re.sub(r',(\s*[}\]])', r'\1', json_str)
                            parsed_data = json.loads(json_str)
                        except json.JSONDecodeError:
                            # If still can't parse, create a fallback response
                            parsed_data = [
                                {
                                    "title": "Market Analysis Brief",
                                    "summary": "Generated from partial response due to API limitations.",
                                }
                            ]
                    else:
                        # No JSON found - create fallback
                        parsed_data = [
                            {
                                "title": "Market Intelligence Brief",
                                "summary": "Strategic insights based on industry analysis.",
                            }
                        ]

            # Ensure we have a list
            if isinstance(parsed_data, dict):
                parsed_data = [parsed_data]

            # Validate and filter items
            valid_briefs = []
            for item in parsed_data:
                if "title" in item and "summary" in item:
                    valid_briefs.append(
                        IntelBrief(title=item["title"], summary=item["summary"])
                    )

            # If no valid briefs, create a fallback
            if not valid_briefs:
                valid_briefs = [
                    IntelBrief(
                        title="Strategic Market Brief",
                        summary="Analysis completed with limited data. Consider reviewing sources.",
                    )
                ]

            return valid_briefs

        except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as e:
            logger.error(f"Failed to parse Gemini response: {str(e)}", exc_info=True)
            # Final fallback - return a default brief
            return [
                IntelBrief(
                    title="Market Intelligence Brief",
                    summary="Analysis completed but encountered an error parsing the AI response. Check logs.",
                )
            ]

    def write_report(self, brief: IntelBrief) -> StrategyReport:
        """Drafts a full strategy report based on the approved intel brief.

        Args:
            brief: The approved IntelBrief model.

        Returns:
            A StrategyReport domain model containing the generated text.
        """
        prompt = textwrap.dedent(f"""
            Act as a Chief Strategy Officer. Write a comprehensive, aggressive 500-word strategic counter-measure report 
            addressing this intelligence brief: 
            Title: '{brief.title}' 
            Summary: '{brief.summary}'
            
            Structure the response with an executive summary, threat analysis, and actionable counter-moves. 
            Do not include the title in the body text. Format with clean paragraphs.
        """).strip()

        def _generate():
            return self._client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config={
                    "temperature": self.temperature,
                    "max_output_tokens": self.max_tokens,
                },
            )

        try:
            response = self._call_with_retry(_generate)
        except Exception as e:
            logger.error(f"Failed to generate report after all retries: {e}")
            # Return a fallback report
            return StrategyReport(
                title=brief.title,
                body_text="Report generation temporarily unavailable. Service encountered a transient error. Please try again later.",
            )

        body_text = response.text.strip()
        # Clean potential markdown code blocks returned by Gemini
        if body_text.startswith("```") and body_text.endswith("```"):
            # Strip the first and last lines (the backticks)
            body_text = "\n".join(body_text.split("\n")[1:-1]).strip()

        return StrategyReport(title=brief.title, body_text=body_text)
