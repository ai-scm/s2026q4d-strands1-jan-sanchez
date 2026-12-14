from strands import Agent, tool
from strands.vended_tools import http_request
from typing import Dict, Any
from travel_agent_prompt import TRAVEL_AGENT_PROMPT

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


# The handler function signature `def handler(event,context)` is what Lambda
# looks for when invoking your function.
def handler(event: Dict[str, Any], _context) -> str:
    travel_agent = Agent(
        model="us.amazon.nova-lite-v1:0",
        system_prompt=TRAVEL_AGENT_PROMPT,
        tools=[flight_search, http_request]
    )

    response = travel_agent(event.get('prompt'))
    return str(response)
