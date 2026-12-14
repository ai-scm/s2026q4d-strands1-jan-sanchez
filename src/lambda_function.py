from strands import Agent, tool
from strands.vended_tools.http_request import http_request
from typing import Dict, Any
import boto3
import os
import json
from travel_agent_prompt import TRAVEL_AGENT_PROMPT

ddb = boto3.resource('dynamodb')
table = ddb.Table(os.environ['SESSIONS_TABLE'])

def get_session_history(session_id: str) -> list:
    """Retrieve conversation history for a session."""
    try:
        response = table.get_item(Key={'sessionID': session_id})
        if 'Item' in response:
            return json.loads(response['Item']['messages'])
        return []
    except Exception as e:
        print(f"Error retrieving session history: {e}")
        return []

def update_session_history(session_id: str, messages: list):
    """Update conversation history for a session."""
    try:
        table.put_item(
            Item={
                'sessionID': session_id,
                'messages': json.dumps(messages)
            }
        )
    except Exception as e:
        print(f"Error updating session history: {e}")

@tool
def flight_search(city: str) -> dict:
    """Get available flight options to a city.

    Args:
        city: The name of the city
    """
    flights = {
        "Atlanta": [
        "AnyCompany 1 Airlines",
        "AnyCompany 2 Airlines"
    ],
    "Seattle": [
        "AnyCompany 1 Airlines",
        "AnyCompany 3 Airlines"
    ],
    "New York": [
        "AnyCompany 1 Airlines",
        "AnyCompany 4"
        ]
    }
    return flights[city]

@tool
def retrieve(text: str) -> str:
    """Find documented tour operators and activities in the Bedrock knowledge base.

    Args:
        text: Search query describing the destination or activity.
    """
    knowledge_base_id = os.environ["KNOWLEDGE_BASE_ID"]
    bedrock = boto3.client("bedrock-agent-runtime")
    response = bedrock.retrieve(
        knowledgeBaseId=knowledge_base_id,
        retrievalQuery={"text": text},
    )
    snippets = [
        result.get("content", {}).get("text")
        for result in response.get("retrievalResults", [])
    ]
    return "\n\n".join(snippet for snippet in snippets if snippet) or "No tour operator information found."


def handler(event: Dict[str, Any], _context) -> str:
    session_history = get_session_history(event["user"]["session_id"])
    travel_agent = Agent(
        model="us.amazon.nova-lite-v1:0",
        system_prompt=TRAVEL_AGENT_PROMPT,
        tools=[flight_search, http_request, retrieve],
        messages=session_history
    )
    response = travel_agent(event.get('prompt'))
    update_session_history(event["user"]["session_id"], travel_agent.   messages)
    return str(response)
