"""Minimal agent for deployment testing — no custom tools, no external imports."""
from google.adk.agents import Agent

root_agent = Agent(
    name="hello_agent",
    model="gemini-2.0-flash",
    instruction="You are a helpful assistant. Answer questions clearly and concisely.",
)
