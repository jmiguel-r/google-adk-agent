"""
base_agent.py — Abstract base class for all ADK agents.

Demonstrates OOP: ABC, @abstractmethod, @property, type hints.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentConfig:
    """Configuration container for any agent."""
    name: str
    model: str = "gemini-2.0-flash"
    max_iterations: int = 5
    metadata: dict = field(default_factory=dict)


class BaseAgent(ABC):
    """
    Abstract base class that every agent in this project must extend.

    Enforces a common interface: configure → run → summarize.
    """

    def __init__(self, config: AgentConfig) -> None:
        self._config = config
        self._initialized = False

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def name(self) -> str:
        return self._config.name

    @property
    def model(self) -> str:
        return self._config.model

    @property
    def is_initialized(self) -> bool:
        return self._initialized

    # ── Abstract interface ─────────────────────────────────────────────────────

    @abstractmethod
    def setup(self) -> None:
        """Initialize agent resources (ADK runner, session, tools)."""
        ...

    @abstractmethod
    def run(self, query: str) -> str:
        """Execute the agent on a given query and return a response."""
        ...

    @abstractmethod
    def summarize(self, result: Any) -> str:
        """Format raw agent output into a human-readable string."""
        ...

    # ── Shared helpers ─────────────────────────────────────────────────────────

    def _require_initialized(self) -> None:
        if not self._initialized:
            raise RuntimeError(
                f"Agent '{self.name}' must be set up before running. "
                "Call setup() first."
            )

    def __repr__(self) -> str:
        status = "ready" if self._initialized else "not initialized"
        return f"<{self.__class__.__name__} name={self.name!r} status={status}>"
