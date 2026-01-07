import os
from dotenv import load_dotenv
load_dotenv()

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import ImageBasedHostedAgentDefinition, ProtocolVersionRecord, AgentProtocol
from azure.identity import DefaultAzureCredential

# Initialize the client
client = AIProjectClient(
    endpoint=os.getenv("AZURE_AI_PROJECT_ENDPOINT"),
    credential=DefaultAzureCredential()
)

# Create the agent from a container image
agent = client.agents.create_version(
    agent_name=os.getenv("AGENT_NAME"),
    definition=ImageBasedHostedAgentDefinition(
        container_protocol_versions=[ProtocolVersionRecord(protocol=AgentProtocol.RESPONSES, version="v1")],
        cpu="1",
        memory="2Gi",
        image=os.getenv("AGENT_CONTAINER_IMAGE"),
        tools=[            
            {
                "type": "mcp",                
                "server_label" : "WeatherMCPAPIM",
                "server_url": os.getenv("REMOTE_MCP_URL"),
                "require_approval":"never",
                "project_connection_id": os.getenv("MCP_TOOL_CONNECTION_ID")
            }
            # {
            #     "type": "mcp",                
            #     "server_label" : "FabricAECDataAgentMCPAPIM",
            #     "server_url": os.getenv("FABRIC_DATAAGENT_MCP_URL"),
            #     "require_approval":"never",
            #     "project_connection_id": "fabric_aec_dataagent"
            # }#,
            # {
            #     "type": "fabric_dataagent_preview",             
            #     "fabric_dataagent_preview": {
            #         "project_connections": [
            #             {
            #                 "project_connection_id": os.getenv("FABRIC_DATAAGENT_CONNECTION_URL")
            #             }
            #         ]
            #     }                
            # }

        ],
        environment_variables={
            "AZURE_AI_PROJECT_ENDPOINT": os.getenv("AZURE_AI_PROJECT_ENDPOINT"),
            "AZURE_AI_MODEL_DEPLOYMENT_NAME": os.getenv("AZURE_AI_MODEL_DEPLOYMENT_NAME"),
            "AZURE_OPENAI_CHAT_DEPLOYMENT_NAME": os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME"),
            "AZURE_OPENAI_ENDPOINT": os.getenv("AZURE_OPENAI_ENDPOINT"),
            "REMOTE_MCP_URL": os.getenv("REMOTE_MCP_URL"),
            #"FABRIC_DATAAGENT_MCP_URL": os.getenv("FABRIC_DATAAGENT_MCP_URL"),
            "APIM_SUBSCRIPTION_KEY": os.getenv("APIM_SUBSCRIPTION_KEY", ""),
            # Tracing configuration
            "AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED": "true",
            "AZURE_SDK_TRACING_IMPLEMENTATION": "opentelemetry",
            "APPLICATIONINSIGHTS_CONNECTION_STRING": os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "")
        }
    )
)