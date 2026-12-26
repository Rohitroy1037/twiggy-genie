from app.database.mongodb import connect_to_database

# Connect to MongoDB
db = connect_to_database()

# Find minimum and maximum dish prices
pipeline = [
    {
        "$group": {
            "_id": None,
            "min_price": {"$min": "$price"},
            "max_price": {"$max": "$price"},
            "total_dishes": {"$sum": 1}
        }
    }
]

result = list(db["dishes"].aggregate(pipeline))

print("\n========== DISH PRICE STATISTICS ==========")

if result:
    print("Minimum Price:", result[0]["min_price"])
    print("Maximum Price:", result[0]["max_price"])
    print("Total Dishes:", result[0]["total_dishes"])
else:
    print("No dishes found.")