"""
main.py — Entry point for the Google ADK Research Agent.

Usage:
    export GOOGLE_API_KEY=your-key
    python main.py
    python main.py "What is Google ADK?"
"""

import sys
from dotenv import load_dotenv
load_dotenv()

from agents.base_agent import AgentConfig
from agents.research_agent import ResearchAgent


def main() -> None:
    # Default demo query if no argument provided
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else (
        "What is Google Agent Development Kit (ADK) and what are its main features?"
    )

    config = AgentConfig(
        name="research_agent",
        model="gemini-3.5-flash-lite",
        max_iterations=5,
        metadata={"version": "1.0.0", "sprint": "1"},
    )

    agent = ResearchAgent(config=config)
    print(repr(agent))  # Shows BaseAgent __repr__ before setup

    agent.setup()
    print(repr(agent))  # Shows BaseAgent __repr__ after setup

    print(f"\n{'='*60}")
    print(f"Query: {query}")
    print("=" * 60)

    response = agent.run(query)
    print(f"\n{response}\n")


if __name__ == "__main__":
    main()
