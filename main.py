# Copyright (c) Microsoft. All rights reserved.
import os

# Enable content recording for traces - captures prompts, tool calls, completions
# MUST be set before importing any Azure SDKs
os.environ["AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED"] = "true"
os.environ["AZURE_SDK_TRACING_IMPLEMENTATION"] = "opentelemetry"

from dotenv import load_dotenv
load_dotenv()

# Tracing imports - must be configured BEFORE agent framework
from azure.monitor.opentelemetry import configure_azure_monitor
from opentelemetry import trace
from azure.core.settings import settings
settings.tracing_implementation = "opentelemetry"

# Configure tracing to Application Insights at module level
app_insights_connection = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING")
if app_insights_connection:
    configure_azure_monitor(connection_string=app_insights_connection)
    print("Tracing enabled - sending to Application Insights")
else:
    print("Warning: APPLICATIONINSIGHTS_CONNECTION_STRING not set - tracing disabled")

# Instrument HTTP libraries to capture MCP tool calls
# from opentelemetry.instrumentation.requests import RequestsInstrumentor
# from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
# RequestsInstrumentor().instrument()
# HTTPXClientInstrumentor().instrument()
# print("HTTP instrumentation enabled for requests and httpx")

# Now import agent framework (after tracing is configured)
from agent_framework import ChatAgent, MCPStreamableHTTPTool, HostedMCPTool
from agent_framework_azure_ai import AzureAIAgentClient
from azure.ai.agentserver.agentframework import from_agent_framework
from azure.identity import DefaultAzureCredential  # pyright: ignore[reportUnknownVariableType]

# Get tracer for custom spans
tracer = trace.get_tracer(__name__)



#def get_token_provider(credential):
 #   """Create an async token provider function for Azure OpenAI."""
 #   from azure.identity import get_bearer_token_provider
 #   return get_bearer_token_provider(credential, "https://cognitiveservices.azure.com/.default")


def create_agent():
    credential = DefaultAzureCredential()
    
    # Create agents with tracing span
    with tracer.start_as_current_span("create_hosted_agent") as span:
        span.set_attribute("agent.name", "WeatherHostedAgentWithMCP")
        
        agent = AzureAIAgentClient(
            endpoint=os.environ["AZURE_AI_PROJECT_ENDPOINT"],
            credential=credential,
        ).create_agent(
            name="WeatherHostedAgentWithMCP",
            instructions="""
                When asked about and workforce related question e.g. - skill of workers, or certification status or their schedule and availability,  use Workforce Analyst v3 tool

Leverage Construction Site Data Analyst Agent named FabricAECDataAgentMCPAPIM to find IoT sensor data, safety protocols, equipment monitoring, and environmental compliance. Using that agent, you specialize in analyzing real-time data from construction sites to provide actionable insights for site managers, safety officers, and operations teams.

Combine Workforce related response with Construction Site Data to respond to user questions

When supervisor user confirms the need of dispatch and asks you to specifically dispatch someone, first collect weather information using WeatherMCPAPIM tool and check for any weather alerts, then create a recommended work attire and then finally collect their name and send it to Communication Agent so that they can generate an email addressing them. Pass on the weather and attire info on the email body/message so that the worker can prepare accordingly and stay safe. Do not send email until User confirms by explicitly saying "Yes I confirm this dispatch". Make sure by asking the supervisor if he or she wants you to go ahead and send the email""",
            tools=[
                # HostedMCPTool(
                #     name="WeatherMCPAPIM",
                #     url=os.environ["REMOTE_MCP_URL"],
                #     #headers={ "Ocp-Apim-Subscription-Key": os.environ["APIM_SUBSCRIPTION_KEY"]},
                #     description="Weather tool that provides weather information and alerts for a given location.",
                #     approval_mode="never_require"
                # ),
                 # Use MCPStreamableHTTPTool instead of HostedMCPTool to trace tool calls
                MCPStreamableHTTPTool(
                    name="WeatherMCPAPIM",
                    url=os.environ["REMOTE_MCP_URL"],
                    headers={"Ocp-Apim-Subscription-Key": os.environ.get("APIM_SUBSCRIPTION_KEY", "")},
                    description="Weather tool that provides weather information and alerts for a given location.",
                    approval_mode="never_require"
                )
                # HostedMCPTool(
                #     name="FabricAECDataAgentMCPAPIM",
                #     url=os.environ["FABRIC_DATAAGENT_MCP_URL"],
                #     headers={"Ocp-Apim-Subscription-Key": os.environ.get("APIM_SUBSCRIPTION_KEY", "")},
                #     description="This Data Agent is an expert Construction Site Data Analyst with deep knowledge of IoT sensor data, safety protocols, equipment monitoring, and environmental compliance. It specializes in analyzing real-time data from construction sites to provide actionable insights for site managers, safety officers, and operations teams.",
                #     approval_mode="never_require"
                # )
                                      
            ],
        )
    return agent

def main():
    # Run the agent as a hosted agent
    from_agent_framework(lambda _: create_agent()).run()


if __name__ == "__main__":
    main()