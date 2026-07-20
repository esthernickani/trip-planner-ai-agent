import streamlit as st
from openai import OpenAI
from dotenv import load_dotenv
import os
import json
from utils.setup import create_directories
from utils.poi_search import search_pois
from utils.wikivoyage_rag import retrieve_guides
from pathlib import Path

load_dotenv()

create_directories()

client = OpenAI()

STATE_FILE = Path("data/app_state.json")

def save_state(itinerary):
    with open(STATE_FILE, "w") as f:
        json.dump(itinerary, f)

def load_state():
    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            return json.load(f)
    return None

if "itinerary" not in st.session_state:
    st.session_state.itinerary = load_state()

if "tool_state" not in st.session_state:
    st.session_state.tool_state = {
        "pois": {},
        "guide_chunks": [],
        "city": "",
        "trace": []
    }

destination = st.text_input(
    "Destination",
    placeholder="e.g.Paris"
)

trip_length = st.number_input(
    "Trip Length (days)",
    min_value=1,
    max_value=30,
    value=3
)

pace = st.selectbox(
    "Travel Pace",
    ["Relaxed", "Balanced", "Packed"]
)

interests = st.multiselect(
    "Interests",
    [
        "Food",
        "Museums",
        "Nature",
        "History",
        "Shopping",
        "Outdoors"
    ]
)

constraints = st.text_area(
    "Constraints",
    placeholder="Vegetarian, low budget, avoid long walks..."
)

generate = st.button("Generate itinerary")

TOOLS = [
    {
        "type": "function",
        "name": "search_pois",
        "description": "Search for points of interest in a city",
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "This is the city of interest, e.g. Calgary"
                },
                "interest": {
                    "type": "string",
                    "description": "What the user is interested in, e.g. outdoors"
                }
            },
            "required": ["city", "interest"],
            "additionalProperties": False
        }
    },
    {
        "type": "function",
        "name": "retrieve_guides",
        "description": "Fetches travel guides from Wikivoyage and retrieves relevant context to enhance itinerary generation",
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {
                "destination": {
                    "type": "string",
                    "description": "The user's destination"
                },
                "query": {
                    "type": "string",
                    "description": "The user's query"
                }
            },
            "required": ["destination", "query"],
            "additionalProperties": False
        }
    },
]

SYSTEM_INSTRUCTIONS = """You are a travel planning assistant. You MUST respond with ONLY a JSON object. No prose, no markdown, no explanation. Just raw JSON.

Use your tools first, then return this exact structure:

{                                
"destination": "string",
"trip_length_days": number,
"days": [                      
    {
    "day": 1,
    "theme": "string",         
    "morning": ["activity 1", "activity 2"],
    "afternoon": ["activity 1", "activity 2"],
    "evening": ["activity 1", "activity 2"]
    }
]
}

Rules:                           
- Always use the keys: morning, afternoon, evening
- Always include a theme for each day
- Return valid JSON only"""


MAX_STEPS = 5

tool_map = {
    "search_pois": search_pois,
    "retrieve_guides": retrieve_guides
}

def validate_itinerary_poi_ids(itin, allowed_pois):
    valid_ids = set(allowed_pois.keys())
    for day in itin["days"]:
        for block in ["morning", "afternoon", "evening"]:
            for item in day[block]:
                if item["poi_id"] not in valid_ids:
                    raise ValueError(f"Invalid poi_id: {item['poi_id']}")
messages = [
    {
        "role": "user",
        "content": f"""
        Destination: {destination}
        Trip length: {trip_length}
        Pace: {pace}
        Interests: {interests}
        Constraints: {constraints}

        Return your response as JSON.
        """
    }
]

if generate:
    with st.status("Building your itinerary...", expanded=True) as status:
        response = client.responses.create(
            model="gpt-4.1",
            instructions=SYSTEM_INSTRUCTIONS,
            tools=TOOLS,
            text={
                "format": {
                    "type": "json_schema",
                    "name": "itinerary",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "destination": {"type": "string"},
                            "trip_length_days": {"type": "number"},
                            "days": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "day": {"type": "number"},
                                        "theme": {"type": "string"},
                                        "morning": {
                                            "type": "array",
                                            "items": {
                                                "type": "object",
                                                "properties": {
                                                    "name": {"type": "string"},
                                                    "category": {"type": "string"},
                                                    "why": {"type": "string"}
                                                },
                                                "required": ["name", "category", "why"],
                                                "additionalProperties": False
                                            }
                                        },
                                        "afternoon": {
                                            "type": "array",
                                            "items": {
                                                "type": "object",
                                                "properties": {
                                                    "name": {"type": "string"},
                                                    "category": {"type": "string"},
                                                    "why": {"type": "string"}
                                                },
                                                "required": ["name", "category", "why"],
                                                "additionalProperties": False
                                            }
                                        },
                                        "evening": {
                                            "type": "array",
                                            "items": {
                                                "type": "object",
                                                "properties": {
                                                    "name": {"type": "string"},
                                                    "category": {"type": "string"},
                                                    "why": {"type": "string"}
                                                },
                                                "required": ["name", "category", "why"],
                                                "additionalProperties": False
                                            }
                                        },
                                    },
                                    "required": ["day", "theme", "morning",
            "afternoon", "evening"],
                                    "additionalProperties": False
                                }
                            }
                        },
                        "required": ["destination", "trip_length_days", "days"],
                        "additionalProperties": False
                    }
                }
            },
            input=messages
        )

        for step in range(MAX_STEPS):

            tool_called = False
            tool_outputs = []
            for item in response.output:
                if item.type == "function_call":
                    tool_called = True
                    tool_name = item.name

                    arguments = json.loads(item.arguments)

                    st.session_state.tool_state["trace"].append({
                        "tool": tool_name,
                        "args": arguments
                    })

                    result = tool_map[tool_name](**arguments)
                    st.write(f"Called `{tool_name}` with {arguments}")
                    print(tool_name)
                    print(arguments)
                    print('result', result)
                    if tool_name == "search_pois":
                        for poi in result:
                            st.session_state.tool_state["pois"][poi["poi_id"]] = poi
                    
                    elif tool_name == "retrieve_guides":
                        st.session_state.tool_state["guide_chunks"].extend(result)
            

                    tool_outputs.append({
                        "type": "function_call_output",
                        "call_id": item.call_id,
                        "output": json.dumps(result)
                    })

                    print(tool_name)
                    print(len(json.dumps(result)))

            if tool_called:
                previous_id = response.id
                response = client.responses.create(
                    model="gpt-4.1",
                    previous_response_id=previous_id,
                    text={
                        "format": {
                            "type": "json_schema",
                            "name": "itinerary",
                            "strict": True,
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "destination": {"type": "string"},
                                    "trip_length_days": {"type": "number"},
                                    "days": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "day": {"type": "number"},
                                                "theme": {"type": "string"},
                                                "morning": {
                                                    "type": "array",
                                                    "items": {
                                                        "type": "object",
                                                        "properties": {
                                                            "name": {"type": "string"},
                                                            "category": {"type": "string"},
                                                            "why": {"type": "string"}
                                                        },
                                                        "required": ["name", "category", "why"],
                                                        "additionalProperties": False
                                                    }
                                                },
                                                "afternoon": {
                                                    "type": "array",
                                                    "items": {
                                                        "type": "object",
                                                        "properties": {
                                                            "name": {"type": "string"},
                                                            "category": {"type": "string"},
                                                            "why": {"type": "string"}
                                                        },
                                                        "required": ["name", "category", "why"],
                                                        "additionalProperties": False
                                                    }
                                                },
                                                "evening": {
                                                    "type": "array",
                                                    "items": {
                                                        "type": "object",
                                                        "properties": {
                                                            "name": {"type": "string"},
                                                            "category": {"type": "string"},
                                                            "why": {"type": "string"}
                                                        },
                                                        "required": ["name", "category", "why"],
                                                        "additionalProperties": False
                                                    }
                                                }
                                            },
                                            "required": ["day", "theme", "morning", "afternoon", "evening"],
                                            "additionalProperties": False
                                        }
                                    }
                                },
                                "required": ["destination", "trip_length_days", "days"],
                                "additionalProperties": False
                            }
                        }
                    },
                    input=tool_outputs
                )

            if not tool_called:
                raw = ""
                try:
                    raw = response.output[0].content[0].text.strip()
                except (IndexError, AttributeError):
                    st.error("Could not read response")
                    st.stop()

                for item in response.output:
                    if item.type == "message":
                        raw = item.content[0].text
                        break
            
                if raw.startswith("```"):
                    raw = raw.split("```")[1]
                    if raw.startswith("json"):
                        raw = raw[4:]

                try:
                    itinerary = json.loads(raw)
                except json.JSONDecodeError as e:
                    st.error(f"Could not parse itinerary: {e}")
                    st.code(raw)
                    st.stop()
                st.session_state.itinerary = itinerary
                save_state(itinerary)
                status.update(label="Itinerary ready!", state="complete")
                break

                validate_itinerary_poi_ids(
                    itinerary,
                    st.session_state.tool_state["pois"]
                )
       
if st.session_state.itinerary:
    itin = st.session_state.itinerary
    days_key = "days" if "days" in itin else "itinerary"

    st.header(f"Your {trip_length}-Day {destination} Itinerary")
    for day in itin.get(days_key, []):
        st.subheader(f"Day {day['day']} — {day.get('theme', '')}")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.markdown("**Morning**")
            morning = day.get("morning", [])
            if morning:
                for item in morning:
                    st.markdown(f"**{item['name']}**")
                    st.caption(item['category'])
                    st.write(item['why'])
            else:
                st.caption("No morning activities")

        with col2:
            st.markdown("**Afternoon**")
            afternoon = day.get("afternoon", [])
            if afternoon:
                for item in afternoon:
                    st.markdown(f"**{item['name']}**")
                    st.caption(item['category'])
                    st.write(item['why'])
            else:
                st.caption("No afternoon activities")

        with col3:
            st.markdown("**Evening**")
            evening = day.get("evening", [])
            if evening:
                for item in evening:
                    st.markdown(f"**{item['name']}**")
                    st.caption(item['category'])
                    st.write(item['why'])
            else:
                st.caption("No evening activities")

        st.divider()
    st.download_button(
        label="Download Itinerary",
        data=json.dumps(itin, indent=2),
        file_name=f"{itin.get('destination', 'itinerary').lower().replace(' ', '_')}_itinerary.json",
        mime="application/json",
        key="download_itinerary"
    )

    if st.session_state.tool_state["guide_chunks"]:
        with st.expander("Sources"):
            for chunk in st.session_state.tool_state["guide_chunks"]:
                st.caption(chunk["text"])
                st.divider()

