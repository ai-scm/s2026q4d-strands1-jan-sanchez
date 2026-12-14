from strands import Agent, tool
from strands.vended_tools import http_request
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
            "AnyCompany01 Airlines",
            "AnyCompany09 Airlines"
        ],
        "Seattle": [
            "AnyCompany05 Airlines",
            "AnyCompany02 Airlines"
        ],
        "New York": [
            "AnyCompany03 Airlines",
            "AnyCompany08 Airlines"
        ]
    }
    return flights[city]

def handler(event: Dict[str, Any], _context) -> str:
    # Get session history
    session_history = get_session_history(event["user"]["session_id"])
    travel_agent = Agent(
        model="us.amazon.nova-lite-v1:0",
        system_prompt=TRAVEL_AGENT_PROMPT,
        tools=[flight_search, http_request],
        messages=session_history
    )

    response = travel_agent(event.get('prompt'))

    # Update session history
    update_session_history(event["user"]["session_id"], travel_agent.   messages)
    return str(response)
