import requests

def query_nominatim(q):
    HEADERS = {
        "User-Agent": "MyTripPlanner/1.0"
    }

    url = "https://nominatim.openstreetmap.org/search"

    params = {
        "q" : q,
        "format": "json",
        "limit" : 1
    }
    response = requests.get(
        url,
        params,
        headers=HEADERS
    )

    response.raise_for_status()
    return response.json()
