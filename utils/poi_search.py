from utils.nominatim import query_nominatim
from utils.overpass import query_overpass
import streamlit as st
import requests
import time

INTEREST_TO_TAGS = {
    "food": [
        ("amenity", "restaurant|cafe|fast_food")
    ],

    "museums": [
        ("tourism", "museum|gallery")
    ],

    "outdoors": [
        ("leisure", "park|nature_reserve"),
        ("natural", "peak|beach|waterfall")
    ],

    "history": [
        ("historic", "castle|monument|memorial|ruins")
    ],

    "entertainment": [
        ("amenity", "cinema|theatre")
    ],

    "shopping": [
        ("shop", "mall|supermarket")
    ],

    "accommodation": [
        ("tourism", "hotel|hostel")
    ]
}

@st.cache_data(ttl=3600)
def geocode_city(city_name):
    response = query_nominatim(city_name)

    if not response:
        raise ValueError(f"Could not find ${city}")
    
    return float(response[0]["lat"]), float(response[0]["lon"])

def build_overpass_query(lat, lon, interest):
    tags = INTEREST_TO_TAGS.get(interest.lower(), [])

    print('tag', tags)
    query_parts = []
    for key, values in tags:
        for value in values.split("|"):
            query_parts.append(
                f'node["{key}"="{value}"](around:5000,{lat},{lon});'
            )
    
    query = f"""
    [out:json];
    (
        {" ".join(query_parts)}
    );
    out;
    """

    return query

@st.cache_data(ttl=3600)
def search_pois(city, interest):
    lat, lon = geocode_city(city)
    query= build_overpass_query(lat, lon, interest)

    for attempt in range(3):
        try:
            data = query_overpass(query)
            break
        except requests.RequestException as e:
            if attempt == 2:
                raise Exception(
                    f"Unable to retrieve POIs after 3 attempts: ${e}"
                )
            
            time.sleep(2)

    results = []

    for item in data["elements"]:
        tags = item.get("tags", {})

        results.append({
            "poi_id": item["id"],
            "name": tags.get("name", "Unnamed"),
            "category": interest,
            "lat": item["lat"],
            "lon": item["lon"],
            "url": f"https://www.openstreetmap.org/node/{item['id']}"
        })


    results = results[:50]
    return results
