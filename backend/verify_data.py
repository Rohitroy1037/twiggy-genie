from app.database.mongodb import connect_to_database, close_database

db = connect_to_database()

print("\nDATABASE VERIFICATION")

print("Database:", db.name)

print("Collections:", db.list_collection_names())

print("\nRestaurant sample:")
restaurant = db["restaurants"].find_one(
    {},
    {"_id": 0}
)
print(restaurant)

print("\nDish sample:")
dish = db["dishes"].find_one(
    {},
    {"_id": 0}
)
print(dish)

print("\nTotal Restaurants:", db["restaurants"].count_documents({}))
print("Total Dishes:", db["dishes"].count_documents({}))

close_database()