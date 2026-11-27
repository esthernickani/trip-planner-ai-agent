import os
import time

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

HEADERS = {
    "User-Agent": "MyTripPlanner/1.0"
}

GEOCODE_URL = "https://api.geoapify.com/v1/geocode/search"
PLACES_URL = "https://api.geoapify.com/v2/places"

# Geoapify place categories for each interest in the app.
# Full list: https://apidocs.geoapify.com/docs/places/#categories
INTEREST_TO_CATEGORIES = {
    "food": "catering.restaurant,catering.cafe,catering.fast_food",
    "museums": "entertainment.museum,entertainment.culture.gallery",
    "nature": "leisure.park,natural,national_park",
    "outdoors": "leisure.park,natural,national_park",
    "history": "tourism.sights,heritage",
    "entertainment": "entertainment.cinema,entertainment.culture.theatre",
    "shopping": "commercial.shopping_mall,commercial.supermarket,commercial.marketplace",
    "accommodation": "accommodation.hotel,accommodation.hostel",
}


def get_api_key():
    key = os.getenv("GEOAPIFY_API_KEY")
    if not key:
        raise RuntimeError("GEOAPIFY_API_KEY is missing from your .env file")
    return key


def geoapify_get(url, params):
    params = {**params, "apiKey": get_api_key()}

    for attempt in range(3):
        try:
            response = requests.get(url, params=params, headers=HEADERS, timeout=15)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            print(f"Geoapify request failed (attempt {attempt + 1}/3): {e}")
            if attempt == 2:
                raise
            time.sleep(1)


@st.cache_data(ttl=3600)
def geocode_city(city_name):
    data = geoapify_get(GEOCODE_URL, {"text": city_name, "limit": 1, "format": "json"})

    if not data.get("results"):
        raise ValueError(f"Could not find {city_name}")

    place = data["results"][0]
    return float(place["lat"]), float(place["lon"])


def osm_url(props, lat, lon):
    raw = props.get("datasource", {}).get("raw", {})
    osm_types = {"n": "node", "w": "way", "r": "relation"}
    osm_type = osm_types.get(raw.get("osm_type"))
    if osm_type and raw.get("osm_id"):
        return f"https://www.openstreetmap.org/{osm_type}/{abs(raw['osm_id'])}"
    return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=18/{lat}/{lon}"


@st.cache_data(ttl=3600)
def search_pois(city, interest):
    categories = INTEREST_TO_CATEGORIES.get(interest.lower())
    if not categories:
        print(f"No categories for interest '{interest}'")
        return []

    lat, lon = geocode_city(city)

    data = geoapify_get(PLACES_URL, {
        "categories": categories,
        "filter": f"circle:{lon},{lat},5000",
        "bias": f"proximity:{lon},{lat}",
        "limit": 50,
    })

    results = []

    for feature in data.get("features", []):
        props = feature.get("properties", {})
        if not props.get("name"):
            continue

        results.append({
            "poi_id": props["place_id"],
            "name": props["name"],
            "category": interest,
            "lat": props["lat"],
            "lon": props["lon"],
            "address": props.get("formatted", ""),
            "url": osm_url(props, props["lat"], props["lon"]),
        })

    print(f"Found {len(results)} places for {city} / {interest}")
    return results
