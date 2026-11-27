import requests

# Public Overpass servers. The main one is often overloaded (502/504),
# so fall back to mirrors that serve the same data.
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

HEADERS = {
    "User-Agent": "MyTripPlanner/1.0"
}


def query_overpass(query):
    last_error = None

    for url in OVERPASS_URLS:
        try:
            response = requests.post(
                url,
                data=query,
                headers=HEADERS,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            print(f"Overpass server failed ({url}): {e}")
            last_error = e

    raise last_error
