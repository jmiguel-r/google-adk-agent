"""
research_agent.py — Concrete Research Agent built on Google ADK.

Inherits from BaseAgent, demonstrates:
  - Inheritance + @abstractmethod implementation
  - ADK Agent / Runner / InMemorySessionService pattern
  - Tool registration via google.adk.tools.FunctionTool
"""

import os
from typing import Any

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool
from google.genai import types as genai_types

from agents.base_agent import AgentConfig, BaseAgent
from tools.search_tool import WebSearchTool


# ── Tool wrapper ──────────────────────────────────────────────────────────────

def web_search(query: str) -> str:
    """
    Search the web for current information about a topic.

    Args:
        query: The search query.

    Returns:
        A formatted string with the top search results.
    """
    tool = WebSearchTool(max_results=5)
    return tool(query)


# ── Agent ─────────────────────────────────────────────────────────────────────

class ResearchAgent(BaseAgent):
    """
    A Research Assistant agent that answers questions by searching the web.

    Extends BaseAgent and implements the full ADK lifecycle:
    setup() → run() → summarize().
    """

    SYSTEM_PROMPT = (
        "You are an expert research assistant. "
        "When asked a question, use the web_search tool to find current, "
        "accurate information. Synthesize the results into a clear, "
        "concise answer. Always cite your sources."
    )

    def __init__(self, config: AgentConfig | None = None) -> None:
        if config is None:
            config = AgentConfig(
                name="research-agent",
                model="gemini-2.0-flash",
                max_iterations=5,
            )
        super().__init__(config)
        self._runner: Runner | None = None
        self._session_service: InMemorySessionService | None = None
        self._session_id: str = "research-session-01"
        self._user_id: str = "user-01"

    # ── BaseAgent implementation ──────────────────────────────────────────────

    def setup(self) -> None:
        """Initialize the ADK runner, session service, and register tools."""
        api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "Set GOOGLE_API_KEY or GEMINI_API_KEY before running."
            )

        adk_agent = Agent(
            name=self.name,
            model=self.model,
            instruction=self.SYSTEM_PROMPT,
            tools=[FunctionTool(web_search)],
        )

        self._session_service = InMemorySessionService()
        self._session_service.create_session(
            app_name=self.name,
            user_id=self._user_id,
            session_id=self._session_id,
        )

        self._runner = Runner(
            agent=adk_agent,
            app_name=self.name,
            session_service=self._session_service,
        )

        self._initialized = True
        print(f"✓ {self.name} ready ({self.model})")

    def run(self, query: str) -> str:
        """Send a query to the agent and return the final text response."""
        self._require_initialized()

        content = genai_types.Content(
            role="user",
            parts=[genai_types.Part(text=query)],
        )

        final_response = ""
        for event in self._runner.run(
            user_id=self._user_id,
            session_id=self._session_id,
            new_message=content,
        ):
            if event.is_final_response() and event.content:
                for part in event.content.parts:
                    if hasattr(part, "text") and part.text:
                        final_response += part.text

        return self.summarize(final_response)

    def summarize(self, result: Any) -> str:
        """Clean and return the agent's text output."""
        if not result:
            return "No response generated."
        return str(result).strip()
