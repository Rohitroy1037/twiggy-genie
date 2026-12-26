# Approximate city centres, used only when the client sends no location.
CITY_CENTRES = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567)
}


def resolve_coordinates(city, latitude=None, longitude=None):
    if latitude is not None and longitude is not None:
        return latitude, longitude

    return CITY_CENTRES.get(city.strip().lower(), (None, None))
