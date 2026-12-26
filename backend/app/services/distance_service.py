import math


def calculate_distance(
    latitude1: float,
    longitude1: float,
    latitude2: float,
    longitude2: float
):
    earth_radius = 6371

    lat1 = math.radians(latitude1)
    lon1 = math.radians(longitude1)

    lat2 = math.radians(latitude2)
    lon2 = math.radians(longitude2)

    difference_lat = lat2 - lat1
    difference_lon = lon2 - lon1

    a = (
        math.sin(difference_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(difference_lon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    distance = earth_radius * c

    return round(distance, 2)

def calculate_travel_time(
    distance_km: float,
    average_speed_kmph: float = 20
):
    if distance_km < 0:
        raise ValueError("Distance cannot be negative")

    if average_speed_kmph <= 0:
        raise ValueError("Speed must be greater than zero")

    travel_time = (distance_km / average_speed_kmph) * 60

    return round(travel_time)

def calculate_delivery_eta(
    preparation_time: int,
    travel_time: int
):
    if preparation_time < 0:
        raise ValueError("Preparation time cannot be negative")

    if travel_time < 0:
        raise ValueError("Travel time cannot be negative")

    total_eta = preparation_time + travel_time

    return total_eta