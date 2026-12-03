"""
deploy_to_vertex.py — Deploy Research Agent to Vertex AI Agent Engine.

Prerequisites:
    pip install google-cloud-aiplatform[adk] google-adk
    gcloud auth application-default login
    gcloud config set project heroic-oarlock-317617

Usage:
    python deploy_to_vertex.py

After deploy, the script prints the resource name and a test query.
Save the resource name — you'll need it to query the deployed agent.
"""

import vertexai
from vertexai.preview import reasoning_engines

from agent import root_agent  # module-level root_agent required by ADK

# ── Config ────────────────────────────────────────────────────────────────────

PROJECT_ID = "heroic-oarlock-317617"
LOCATION = "us-central1"
STAGING_BUCKET = "gs://heroic-oarlock-317617-adk-staging"
DISPLAY_NAME = "research-agent-v1"
DESCRIPTION = "Research Agent built with Google ADK — Sprint 2 deployment"

REQUIREMENTS = [
    "google-adk>=2.15.0",
    "google-cloud-aiplatform[adk,agent_engines]>=1.60.0",
    "google-generativeai>=0.8.0",
    "python-dotenv>=1.0.0",
    "pydantic>=2.0.0",
]

# ── Deploy ────────────────────────────────────────────────────────────────────

def deploy() -> None:
    print(f"Initializing Vertex AI — project={PROJECT_ID}, region={LOCATION}")
    vertexai.init(project=PROJECT_ID, location=LOCATION, staging_bucket=STAGING_BUCKET)

    app = reasoning_engines.AdkApp(
        agent=root_agent,
        enable_tracing=True,
    )

    print("Deploying to Vertex AI Agent Engine… (this takes ~3–5 min)")
    remote_app = reasoning_engines.ReasoningEngine.create(
        app,
        requirements=REQUIREMENTS,
        display_name=DISPLAY_NAME,
        description=DESCRIPTION,
    )

    resource_name = remote_app.resource_name
    print(f"\n✅ Deploy successful!")
    print(f"   Resource name: {resource_name}")
    print(f"\nSave this resource name — add it to README and .env:")
    print(f"   AGENT_ENGINE_RESOURCE={resource_name}")

    # Quick smoke test
    print("\nRunning smoke test query…")
    session = remote_app.create_session(user_id="deploy-test")
    response_parts = []
    for event in remote_app.stream_query(
        user_id="deploy-test",
        session_id=session["id"],
        message="What is Google ADK and what does it simplify?",
    ):
        if hasattr(event, "content") and event.content:
            for part in event.content.parts:
                if hasattr(part, "text") and part.text:
                    response_parts.append(part.text)

    answer = "".join(response_parts).strip()
    print(f"\nAgent response:\n{answer[:500]}{'...' if len(answer) > 500 else ''}")
    print("\nDone. Update README with the resource name above.")


if __name__ == "__main__":
    deploy()
