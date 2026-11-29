import os 
import requests


def get_coordinates(city: str):
    """Geocode a city name into latitude and longitude using OpenStreetMap (Nominatim)."""
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": city, "format": "json", "limit": 1}
    headers = {"User-Agent": "CustomEventMuseumFinder/1.0"}
    
    response = requests.get(url, params=params, headers=headers)
    data = response.json()
    if not data:
        return None, None
    return float(data[0]["lat"]), float(data[0]["lon"])

def fetch_museums(lat: float, lon: float, interest: str, radius_meters: int = 10000):
    """
    Query OpenStreetMap's Overpass API for permanent museums near coordinates.
    Filters by interest keyword against museum names, subjects, or descriptions.
    """
    overpass_url = "https://overpass-api.de/api/interpreter"
    # Overpass QL query: find nodes/ways tagged tourism=museum within radius
    query = f"""
    [out:json][timeout:25];
    (
      node["tourism"="museum"](around:{radius_meters},{lat},{lon});
      way["tourism"="museum"](around:{radius_meters},{lat},{lon});
    );
    out center;
    """
    response = requests.post(overpass_url, data={"data": query})
    if response.status_code != 200:
        return []

    results = []
    interest_lower = interest.lower()
    
    for element in response.json().get("elements", []):
        tags = element.get("tags", {})
        name = tags.get("name")
        if not name:
            continue
            
        # Combine searchable metadata fields (name, museum type, subject, description)
        searchable_text = " ".join([
            name,
            tags.get("museum", ""),
            tags.get("subject", ""),
            tags.get("description", "")
        ]).lower()
        
        # Include if interest matches metadata, or if no specific filter matches, flag as general museum
        if interest_lower in searchable_text:
            results.append({
                "name": name,
                "type": tags.get("museum", "General Museum"),
                "website": tags.get("website", "No website listed")
            })
            
    return results

def fetch_events(city: str, interest: str, api_key: str):
    """Query Ticketmaster Discovery API for scheduled events matching city and interest."""
    if not api_key or api_key == "YOUR_TICKETMASTER_API_KEY":
        return [{"name": "API Key missing - skipping live events", "date": "N/A", "venue": "N/A"}]

    url = "https://app.ticketmaster.com/discovery/v2/events.json"
    params = {
        "apikey": api_key,
        "city": city,
        "keyword": interest,
        "size": 5
    }
    response = requests.get(url, params=params)
    if response.status_code != 200:
        return []

    events = []
    embedded = response.json().get("_embedded", {})
    for item in embedded.get("events", []):
        venue_name = item.get("_embedded", {}).get("venues", [{}])[0].get("name", "Unknown Venue")
        events.append({
            "name": item.get("name"),
            "date": item.get("dates", {}).get("start", {}).get("localDate", "TBA"),
            "venue": venue_name
        })
    return events

def discover_activities(city: str, interest: str, tm_api_key: str = ""):
    print(f"Searching for '{interest}' in {city}...\n")
    
    lat, lon = get_coordinates(city)
    if not lat:
        print(f"Could not locate '{city}'.")
        return

    # 1. Fetch Permanent Museums (No scheduled event required)
    museums = fetch_museums(lat, lon, interest)
    print(f"--- PERMANENT MUSEUMS MATCHING '{interest.upper()}' ---")
    if museums:
        for m in museums:
            print(f"* {m['name']} ({m['type']}) - {m['website']}")
    else:
        print("No specialized museums matched that exact keyword (try broader terms like 'art', 'history', 'science', or 'museum').")

    print("\n--- UPCOMING SCHEDULED EVENTS ---")
    # 2. Fetch Scheduled Events
    events = fetch_events(city, interest, tm_api_key)
    if events:
        for e in events:
            print(f"* {e['name']} | Date: {e['date']} | Venue: {e['venue']}")
    else:
        print("No upcoming events found for this keyword.")

if __name__ == "__main__":
    # Example usage:
    # Get a free Ticketmaster key at https://developer.ticketmaster.com/
    
    #TICKETMASTER_KEY = "YOUR_TICKETMASTER_API_KEY"
    TICKETMASTER_KEY = os.environ.get("TICKETMASTER_API_KEY")

    if not TICKETMASTER_KEY:
        raise RuntimeError("Missing TICKETMASTER_API_KEY environment variable")


    user_city = input("Enter city (e.g., Antwerp, Brussels, Amsterdam): ")
    user_interest = input("Enter interest (e.g., art, history, music, science): ")
    
    discover_activities(user_city, user_interest, TICKETMASTER_KEY)