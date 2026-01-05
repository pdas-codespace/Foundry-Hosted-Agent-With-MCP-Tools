#!/usr/bin/env python3
"""
Call a deployed Microsoft Foundry hosted agent

There are two ways to call a hosted agent:
1. Through an Agent Application (published) - use the application endpoint
2. Directly from the project (unpublished) - use the project endpoint with agent reference
"""

import os
# Enable content recording for traces - MUST be set before importing Azure SDKs
os.environ["AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED"] = "true"

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from azure.ai.projects import AIProjectClient
from openai import OpenAI
from dotenv import load_dotenv
load_dotenv()

# Import tracing components
from azure.monitor.opentelemetry import configure_azure_monitor
from opentelemetry import trace
from opentelemetry.instrumentation.openai_v2 import OpenAIInstrumentor

# Configuration
PROJECT_ENDPOINT = os.getenv("AZURE_AI_PROJECT_ENDPOINT")
AGENT_NAME = os.getenv("AGENT_NAME")
MODEL_NAME = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME", "gpt-5")

# Initialize the client
credential = DefaultAzureCredential()

with AIProjectClient(endpoint=PROJECT_ENDPOINT, credential=credential) as client:
    # Get the latest hosted agent version
    versions = list(client.agents.list_versions(agent_name=AGENT_NAME))
    if not versions:
        raise ValueError(f"No versions found for agent: {AGENT_NAME}")

    agent = versions[0]  # Latest version
    print(f"Using agent: {agent.name}, version: {agent.version}, id: {agent.id}")

    # Configure Azure Monitor for tracing
    connection_string = client.telemetry.get_application_insights_connection_string()
    if connection_string:
        configure_azure_monitor(connection_string=connection_string)
        print(f"Tracing enabled - sending to Application Insights")
    else:
        print("Warning: No Application Insights connection string found")

    # Set up OpenTelemetry tracer
    tracer = trace.get_tracer(__name__)
    
    # Instrument OpenAI SDK to capture tool calls and completions
    OpenAIInstrumentor().instrument()

    # Create OpenAI client with the correct scope for Foundry
    # Use the project endpoint with /openai appended
    token_provider = get_bearer_token_provider(credential, "https://ai.azure.com/.default")
    
    openai_client = OpenAI(
        api_key=token_provider(),  # OpenAI client expects string, not callable
        base_url=f"{PROJECT_ENDPOINT}/openai",
        default_query={"api-version": "2025-05-15-preview"}
    )

    # Wrap the agent call in a trace span
    with tracer.start_as_current_span("hosted_agent_call") as span:
        # Add custom attributes to the span
        span.set_attribute("agent.name", agent.name)
        span.set_attribute("agent.version", agent.version)
        span.set_attribute("agent.id", agent.id or "unknown")
        
        # Reference the hosted agent using the Responses API
        print("\nSending request to hosted agent...")
        stream_response = openai_client.responses.create(
            stream=True,        
            input="are there any active device alerts across any of our worksites?",
            extra_body={"agent": {"name": agent.name, "type": "agent_reference"}}
        )

        # Process the streaming response
        for event in stream_response:
            if event.type == "response.created":
                print(f"Response created with ID: {event.response.id}")
                span.set_attribute("response.id", event.response.id)
            elif event.type == "response.output_text.delta":
                print(event.delta, end="", flush=True)
            elif event.type == "response.text.done":
                print("\nResponse done!")
            elif event.type == "response.completed":
                print(f"\n\nFull response: {event.response.output_text}")
                span.set_attribute("response.output_length", len(event.response.output_text))

print("\nTraces sent to Application Insights. Check Foundry portal → Observability → Tracing")