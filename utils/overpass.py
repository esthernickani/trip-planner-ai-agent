import requests

def query_overpass(query):
    HEADERS = {
        "User-Agent": "MyTripPlanner/1.0"
    }

    url = "https://overpass-api.de/api/interpreter"

    response = requests.post(
        url,
        data=query,
        headers=HEADERS,
        timeout=30
    )

    response.raise_for_status()
    return response.json()
