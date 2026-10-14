# Google ADK Research Agent

An AI-powered Research Assistant built with **Google Agent Development Kit (ADK)** and **Gemini 2.0 Flash**, demonstrating production-grade OOP patterns for agentic systems.

## Architecture

```
google-adk-agent/
├── agents/
│   ├── base_agent.py       # Abstract base class (ABC, @abstractmethod, @property)
│   └── research_agent.py   # Concrete agent: ADK Runner + InMemorySessionService
├── tools/
│   └── search_tool.py      # WebSearchTool (dataclass, callable class, fallback)
├── main.py                 # Entry point
└── requirements.txt
```

### OOP Patterns Used

| Pattern | Where |
|---|---|
| Abstract Base Class (`ABC`) | `BaseAgent` — enforces `setup()`, `run()`, `summarize()` |
| `@abstractmethod` | All three agent interface methods |
| `@property` | `name`, `model`, `is_initialized` |
| `dataclass` | `AgentConfig`, `SearchResult`, `SearchResponse` |
| Inheritance | `ResearchAgent` extends `BaseAgent` |
| Callable class | `WebSearchTool.__call__()` |

### ADK Components

| Component | Role |
|---|---|
| `google.adk.agents.Agent` | Defines the LLM agent with tools and instructions |
| `google.adk.runners.Runner` | Executes the agent event loop |
| `google.adk.sessions.InMemorySessionService` | Manages conversation state |
| `google.adk.tools.FunctionTool` | Wraps Python functions as ADK tools |

## Quick Start

```bash
# 1. Clone and install
git clone https://github.com/jmiguel-r/google-adk-agent.git
cd google-adk-agent
pip install -r requirements.txt

# 2. Set your API key
cp .env.example .env
# Edit .env → add your GOOGLE_API_KEY

# 3. Run
python main.py
python main.py "What are the latest trends in AI agents 2024?"
```

## Example Output

```
<ResearchAgent name='research-agent' status=not initialized>
✓ research-agent ready (gemini-2.0-flash)
<ResearchAgent name='research-agent' status=ready>

============================================================
Query: What is Google ADK?
============================================================

Google ADK (Agent Development Kit) is an open-source Python framework
released by Google in April 2025 for building production-ready AI agents.
It is Gemini-native and integrates with Vertex AI for deployment...
```

## Tech Stack

- **Google ADK** `>=0.3.0`
- **Gemini 2.0 Flash** via `google-generativeai`
- **Python 3.11+**
- **Pydantic v2** (data validation)

## Author

**José Miguel Ramírez** — AI/ML Engineer  
[GitHub](https://github.com/jmiguel-r) · [LinkedIn](https://linkedin.com/in/jmiguel-r)
