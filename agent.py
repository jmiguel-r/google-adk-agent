"""
agent.py — Deployment entrypoint for Vertex AI Agent Engine.

ADK Agent Engine requires a module-level `root_agent` variable.
This file exposes the ResearchAgent's underlying ADK Agent instance
so it can be discovered and deployed by `adk deploy agent_engine`.

Usage (local test):
    adk web  # starts local dev UI

Usage (deploy):
    adk deploy agent_engine --project=heroic-oarlock-317617 --region=us-central1 .
"""

import json
import urllib.parse
import urllib.request
from google.adk.agents import Agent
from google.adk.tools import FunctionTool


# ── Tool (self-contained — avoids module path issues in Agent Engine) ─────────

def web_search(query: str) -> str:
    """
    Search the web for current information about a topic.

    Args:
        query: The search query string.

    Returns:
        A formatted string with top search results and sources.
    """
    params = urllib.parse.urlencode({
        "q": query, "format": "json", "no_html": "1", "skip_disambig": "1",
    })
    url = f"https://api.duckduckgo.com/?{params}"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode())
        lines = [f"Search results for '{query}':\n"]
        if data.get("Abstract"):
            lines.append(
                f"1. [{data.get('Heading', 'Result')}]({data.get('AbstractURL', '')})\n"
                f"{data['Abstract']}"
            )
        for i, t in enumerate(data.get("RelatedTopics", [])[:4], 2):
            if "Text" in t and "FirstURL" in t:
                lines.append(f"{i}. [{t['Text'][:60]}]({t['FirstURL']})\n{t['Text']}")
        return "\n\n".join(lines) if len(lines) > 1 else f"No results for: {query}"
    except Exception:
        return f"Search unavailable. Query was: {query}"


# ── Root agent (required by ADK Agent Engine) ─────────────────────────────────

root_agent = Agent(
    name="research_agent",
    model="gemini-3.5-flash-lite",
    instruction=(
        "You are an expert research assistant. "
        "When asked a question, use the web_search tool to find current, "
        "accurate information. Synthesize the results into a clear, "
        "concise answer. Always cite your sources with URLs."
    ),
    tools=[FunctionTool(web_search)],
)
