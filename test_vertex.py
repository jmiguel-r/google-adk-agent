"""
test_vertex.py — Query the deployed agent on Vertex AI Agent Engine.

Usage:
    python test_vertex.py
"""

import vertexai
from vertexai.preview import reasoning_engines

PROJECT_ID = "heroic-oarlock-317617"
LOCATION = "us-central1"
RESOURCE_NAME = "projects/84818861361/locations/us-central1/reasoningEngines/4686548741505679360"

vertexai.init(project=PROJECT_ID, location=LOCATION)

print(f"Connecting to agent: {RESOURCE_NAME}")
agent = reasoning_engines.ReasoningEngine(RESOURCE_NAME)

print("Creating session...")
session = agent.create_session(user_id="test-user")
print(f"Session created: {session['id']}")

query = "What are the latest trends in AI agents?"
print(f"\nQuery: {query}\n{'='*60}\n")

for event in agent.stream_query(
    user_id="test-user",
    session_id=session["id"],
    message=query,
):
    if hasattr(event, "content") and event.content:
        for part in event.content.parts:
            if hasattr(part, "text") and part.text:
                print(part.text, end="", flush=True)

print("\n")
