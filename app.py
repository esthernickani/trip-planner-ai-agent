import streamlit as st
from openai import OpenAI
from dotenv import load_dotenv
import os
import json
from utils.setup import create_directories
from utils.poi_search import search_pois
from utils.wikivoyage_rag import retrieve_guides
from pathlib import Path

st.set_page_config(
    page_title="AI Trip Planner",
    page_icon="🧭",
    layout="wide"
)

load_dotenv()

create_directories()

client = OpenAI()

STATE_FILE = Path("data/app_state.json")
PLACES_FILE = Path("data/app_places.json")

def save_state(itinerary, places=None):
    with open(STATE_FILE, "w") as f:
        json.dump(itinerary, f)
    with open(PLACES_FILE, "w") as f:
        json.dump(places or {}, f)

def load_state():
    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            return json.load(f)
    return None

def load_places():
    if PLACES_FILE.exists():
        with open(PLACES_FILE) as f:
            return json.load(f)
    return {}

if "itinerary" not in st.session_state:
    st.session_state.itinerary = load_state()

if "places" not in st.session_state:
    st.session_state.places = load_places()

if "tool_state" not in st.session_state:
    st.session_state.tool_state = {
        "pois": {},
        "guide_chunks": [],
        "city": "",
        "trace": []
    }

st.title("🧭 AI Trip Planner")
st.markdown(
    "Day-by-day itineraries built from **real places** on OpenStreetMap "
    "and **Wikivoyage** travel guides, not made-up suggestions."
)

with st.form("trip_form", border=True):
    col_a, col_b = st.columns([3, 1])
    with col_a:
        destination = st.text_input(
            "Destination",
            placeholder="e.g. Paris"
        )
    with col_b:
        trip_length = st.number_input(
            "Trip length (days)",
            min_value=1,
            max_value=30,
            value=3
        )

    col_c, col_d = st.columns([1, 3])
    with col_c:
        pace = st.selectbox(
            "Travel pace",
            ["Relaxed", "Balanced", "Packed"]
        )
    with col_d:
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

    generate = st.form_submit_button(
        "✨ Generate itinerary",
        type="primary",
        width="stretch"
    )

if generate and not destination.strip():
    st.warning("Please enter a destination.")
    generate = False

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
    # Start fresh so places/sources from a previous trip don't carry over.
    st.session_state.tool_state = {
        "pois": {},
        "guide_chunks": [],
        "city": destination,
        "trace": []
    }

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
                    if tool_name == "search_pois":
                        st.write(f"📍 Found {len(result)} **{arguments['interest']}** places in {arguments['city']}")
                    else:
                        st.write(f"📖 Read the Wikivoyage guide for **{arguments['destination']}**")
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
                st.session_state.places = {
                    str(k): v for k, v in st.session_state.tool_state["pois"].items()
                }
                save_state(itinerary, st.session_state.places)
                status.update(label="Itinerary ready!", state="complete")
                break

                validate_itinerary_poi_ids(
                    itinerary,
                    st.session_state.tool_state["pois"]
                )
       
TIME_BLOCKS = [
    ("morning", "🌅", "Morning", "#F59E0B"),
    ("afternoon", "☀️", "Afternoon", "#0F766E"),
    ("evening", "🌙", "Evening", "#4F46E5"),
]


def find_place(name, places):
    """Match an itinerary activity to a real place the AI found, by name."""
    target = name.strip().lower()
    for place in places.values():
        place_name = place["name"].strip().lower()
        if place_name == target or place_name in target or target in place_name:
            return place
    return None


def render_activity(item, places):
    with st.container(border=True):
        st.markdown(f"**{item['name']}**")
        st.markdown(f":green-badge[{item['category']}]")
        st.write(item["why"])
        place = find_place(item["name"], places)
        if place:
            if place.get("address"):
                st.caption(f"📍 {place['address']}")
            st.markdown(f"[View on map ↗]({place['url']})")


def itinerary_to_html(itin, places):
    """A standalone, printable page for the itinerary download."""
    from html import escape

    days_html = []
    for day in itin.get("days", []):
        blocks = []
        for key, icon, label, color in TIME_BLOCKS:
            items = day.get(key, [])
            if not items:
                continue
            cards = []
            for item in items:
                place = find_place(item["name"], places)
                where = ""
                if place:
                    addr = escape(place.get("address") or "View on map")
                    where = f'<a class="where" href="{escape(place["url"])}">📍 {addr}</a>'
                cards.append(
                    f'<div class="card"><div class="name">{escape(item["name"])}</div>'
                    f'<span class="tag">{escape(item["category"])}</span>'
                    f'<p>{escape(item["why"])}</p>{where}</div>'
                )
            blocks.append(
                f'<div class="block"><h3 style="color:{color}">{icon} {label}</h3>'
                + "".join(cards) + "</div>"
            )
        days_html.append(
            f'<section><h2>Day {escape(str(day["day"]))}'
            f'<span class="theme"> · {escape(day.get("theme", ""))}</span></h2>'
            f'<div class="blocks">{"".join(blocks)}</div></section>'
        )

    dest = escape(str(itin.get("destination", "Your trip")))
    n_days = escape(str(int(itin.get("trip_length_days", len(itin.get("days", []))))))
    return f"""<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{dest} itinerary</title>
<style>
  body {{ font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
         background: #FAFAF7; color: #1F2933; max-width: 960px; margin: 0 auto; padding: 32px 16px; }}
  h1 {{ color: #0F766E; margin-bottom: 4px; }}
  .sub {{ color: #6B7280; margin-top: 0; }}
  section {{ margin-top: 32px; page-break-inside: avoid; }}
  h2 {{ border-bottom: 2px solid #0F766E; padding-bottom: 6px; }}
  .theme {{ font-weight: normal; color: #6B7280; }}
  .blocks {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; }}
  h3 {{ margin: 8px 0; font-size: 1rem; }}
  .card {{ background: #fff; border: 1px solid #E5E7EB; border-radius: 10px; padding: 12px 14px; margin-bottom: 10px; }}
  .name {{ font-weight: 600; }}
  .tag {{ display: inline-block; background: #DCFCE7; color: #166534; border-radius: 6px;
          font-size: 0.75rem; padding: 2px 8px; margin-top: 4px; }}
  .card p {{ margin: 8px 0 4px; line-height: 1.45; }}
  .where {{ font-size: 0.85rem; color: #0F766E; text-decoration: none; }}
  footer {{ margin-top: 40px; color: #9CA3AF; font-size: 0.8rem; }}
</style></head>
<body>
<h1>🧭 {dest}</h1>
<p class="sub">{n_days}-day itinerary</p>
{"".join(days_html)}
<footer>Made with AI Trip Planner · Places from OpenStreetMap · Guides from Wikivoyage</footer>
</body></html>"""


if st.session_state.itinerary:
    itin = st.session_state.itinerary
    days_key = "days" if "days" in itin else "itinerary"
    days = itin.get(days_key, [])
    places = st.session_state.places

    st.divider()
    n_days = int(itin.get("trip_length_days", len(days)))
    st.header(f"Your {n_days}-day {itin.get('destination', destination)} itinerary")

    if days:
        tabs = st.tabs([f"Day {day['day']}" for day in days])
        for tab, day in zip(tabs, days):
            with tab:
                st.subheader(day.get("theme", ""))
                cols = st.columns(3)
                for col, (key, icon, label, _) in zip(cols, TIME_BLOCKS):
                    with col:
                        st.markdown(f"#### {icon} {label}")
                        items = day.get(key, [])
                        if items:
                            for item in items:
                                render_activity(item, places)
                        else:
                            st.caption(f"Nothing planned. Free {label.lower()}!")

    # Map: pin every itinerary activity we can match to a real place.
    map_rows = []
    for day in days:
        for key, _, label, color in TIME_BLOCKS:
            for item in day.get(key, []):
                place = find_place(item["name"], places)
                if place:
                    map_rows.append({
                        "lat": place["lat"],
                        "lon": place["lon"],
                        "color": color,
                    })

    if map_rows:
        st.subheader("🗺️ On the map")
        st.caption("🟠 Morning · 🟢 Afternoon · 🔵 Evening")
        st.map(map_rows, latitude="lat", longitude="lon", color="color", size=40)

    file_stem = f"{itin.get('destination', 'itinerary').lower().replace(' ', '_')}_itinerary"
    col_dl, col_json, _ = st.columns([1, 1, 2])
    with col_dl:
        st.download_button(
            label="⬇️ Download itinerary",
            data=itinerary_to_html(itin, places),
            file_name=f"{file_stem}.html",
            mime="text/html",
            type="primary",
            key="download_itinerary"
        )
    with col_json:
        st.download_button(
            label="Download as JSON",
            data=json.dumps(itin, indent=2),
            file_name=f"{file_stem}.json",
            mime="application/json",
            key="download_itinerary_json"
        )
    st.caption("Tip: open the downloaded file in your browser and use File → Print → Save as PDF.")

    if st.session_state.tool_state["guide_chunks"]:
        with st.expander("📚 Sources from Wikivoyage"):
            for chunk in st.session_state.tool_state["guide_chunks"]:
                st.caption(chunk["text"])
                st.divider()

