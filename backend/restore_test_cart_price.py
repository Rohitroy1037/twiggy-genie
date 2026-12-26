from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database
)

USER_ID = "f28d21f3-2877-4441-852d-dc69d110a724"
DISH_ID = "D0051"

connect_to_database()
db = get_database()

dish = db["dishes"].find_one({"id": DISH_ID})

if not dish:
    raise RuntimeError("Dish not found")

result = db["carts"].update_one(
    {
        "user_id": USER_ID,
        "items.dish_id": DISH_ID
    },
    {
        "$set": {
            "items.$.price": dish["price"]
        }
    }
)

print("Modified:", result.modified_count)
print("Restored price:", dish["price"])

close_database()