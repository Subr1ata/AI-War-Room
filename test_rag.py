#!/usr/bin/env python3
"""
Quick test script for the Competitive Intelligence War Room.
Run this to verify your RAG pipeline is working correctly.
"""

import os
import sys
from dotenv import load_dotenv

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from infrastructure.ai_adapter import GeminiAdapter
from infrastructure.search_adapter import DuckDuckGoAdapter
from application.use_cases import GenerateBriefsUseCase


def test_search_adapter():
    """Test the DuckDuckGo search functionality."""
    print("🔍 Testing DuckDuckGo search...")

    search_service = DuckDuckGoAdapter()
    context = search_service.fetch_latest_news("electric vehicles")

    print("✅ Search results retrieved:")
    print(f"Context length: {len(context)} characters")
    print(f"First 200 chars: {context[:200]}...")
    print()

    return context


def test_ai_adapter(context):
    """Test the Gemini AI adapter with real context."""
    print("🤖 Testing Gemini AI with real-time context...")

    # Note: You'll need to set up your .env file for this to work
    load_dotenv()
    gemini_key = os.getenv("GEMINI_API_KEY")

    if not gemini_key:
        print("❌ GEMINI_API_KEY not found in .env file")
        return None

    ai_service = GeminiAdapter(api_key=gemini_key)
    briefs = ai_service.generate_briefs("electric vehicles", context)

    print(f"✅ Generated {len(briefs)} intelligence briefs:")
    for i, brief in enumerate(briefs, 1):
        print(f"{i}. {brief.title}")
        print(f"   {brief.summary[:100]}...")
    print()

    return briefs


def test_complete_pipeline():
    """Test the complete RAG pipeline."""
    print("🚀 Testing complete RAG pipeline...")

    load_dotenv()
    gemini_key = os.getenv("GEMINI_API_KEY")

    if not gemini_key:
        print("❌ GEMINI_API_KEY not found in .env file")
        return

    # Initialize components
    ai_service = GeminiAdapter(api_key=gemini_key)
    search_service = DuckDuckGoAdapter()
    generate_briefs_uc = GenerateBriefsUseCase(ai_service, search_service)

    # Execute pipeline
    result = generate_briefs_uc.execute("electric vehicles")

    print("✅ Complete pipeline executed successfully!")
    print(f"Result type: {type(result)}")
    if isinstance(result, list):
        print(f"Result list length: {len(result)} items")
        result_str = str(result)
        print(f"Result string length: {len(result_str)} characters")
        print("First 300 chars of result:")
        print(result_str[:300] + "...")
    else:
        print(f"Result length: {len(result)} characters")
        print("First 300 chars of result:")
        print(result[:300] + "...")
    print()


def main():
    """Run all tests."""
    print("🎯 Competitive Intelligence War Room - Quick Test")
    print("=" * 50)

    try:
        # Test 1: Search functionality
        context = test_search_adapter()

        # Test 2: AI functionality (requires API key)
        briefs = test_ai_adapter(context)

        # Test 3: Complete pipeline (requires API key)
        if briefs:
            test_complete_pipeline()

        print("🎉 All tests completed!")
        print("\nNext steps:")
        print("1. Set up your .env file with API keys")
        print("2. Configure your Notion databases")
        print("3. Start the MCP server: python main.py")
        print("4. Use the MCP functions in Windsurf IDE")

    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        print("\nTroubleshooting:")
        print(
            "1. Make sure you're in the virtual environment: source venv/bin/activate"
        )
        print(
            "2. Install dependencies: pip install -r requirements.txt duckduckgo-search"
        )
        print("3. Check your .env file configuration")


if __name__ == "__main__":
    main()
