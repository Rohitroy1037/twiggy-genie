from app.services.distance_service import (
    calculate_distance,
    calculate_travel_time,
    calculate_delivery_eta
)

# Restaurant coordinates
restaurant_lat = 28.60094
restaurant_lng = 77.282

# Customer coordinates (illustrative)
customer_lat = 28.61000
customer_lng = 77.29000

# Step 1: Calculate distance
distance = calculate_distance(
    restaurant_lat,
    restaurant_lng,
    customer_lat,
    customer_lng
)

# Step 2: Calculate travel time
travel_time = calculate_travel_time(distance)

# Step 3: Calculate preparation time
preparation_time = 20

# Step 4: Calculate total ETA
total_eta = calculate_delivery_eta(
    preparation_time,
    travel_time
)

print("Distance:", distance, "km")
print("Travel Time:", travel_time, "minutes")
print("Preparation Time:", preparation_time, "minutes")
print("Total Delivery ETA:", total_eta, "minutes")