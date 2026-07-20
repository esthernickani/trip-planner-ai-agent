# AI Trip Planner

An agentic AI system that builds personalized travel itineraries using real data — not made-up suggestions.

## How it works

The app uses an agentic loop powered by the OpenAI Responses API. Instead of just asking the AI to generate a trip, it gives the AI access to two tools and lets it decide what to look up before writing the plan.

**Tool 1 — `search_pois`**
Converts the destination to coordinates using the Nominatim API (OpenStreetMap), then queries the Overpass API to find real points of interest within 5km — restaurants, museums, parks, monuments — based on the user's interests.

**Tool 2 — `retrieve_guides`**
Fetches the Wikivoyage travel article for the destination, cleans the HTML, splits it into chunks, builds a TF-IDF index using scikit-learn, and returns the top 3 most relevant excerpts based on cosine similarity to the user's query. This is a RAG (retrieval-augmented generation) pipeline built from scratch.

Once the AI has gathered real place data and relevant travel context, it writes a structured day-by-day itinerary with morning, afternoon, and evening blocks — including a "why" explanation for each place.

## Features

- Agentic tool-calling loop (up to 5 rounds)
- Live POI data from OpenStreetMap via Nominatim + Overpass API
- Custom RAG pipeline over Wikivoyage travel guides
- Structured JSON output enforced via json_schema
- Day/block itinerary rendering with morning, afternoon, evening columns
- Source citations showing which Wikivoyage excerpts were used
- Download itinerary as JSON
- Session state + file persistence so itineraries survive page refreshes

## Tech stack

- Python
- Streamlit
- OpenAI Responses API (gpt-4.1)
- OpenStreetMap (Nominatim + Overpass)
- scikit-learn (TF-IDF + cosine similarity)
- BeautifulSoup

## Setup

```bash
git clone https://github.com/esthernickani/trip-planner-ai-agent.git
cd trip-planner-ai-agent
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file:

```
OPENAI_API_KEY=your_key_here
```

Run the app:

```bash
streamlit run app.py
```
