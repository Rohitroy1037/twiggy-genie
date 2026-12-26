
import json
from pathlib import Path

from app.database.mongodb import connect_to_database, close_database


DATASET_PATH = (
    Path(__file__).resolve().parent.parent
    / "dataset"
    / "twiggy_genie_v1"
)


def load_json(filename):
    file_path = DATASET_PATH / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def import_data():
    db = connect_to_database()

    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    # Clear only these two dataset collections
    db["restaurants"].delete_many({})
    db["dishes"].delete_many({})

    # Insert restaurant data
    if restaurants:
        db["restaurants"].insert_many(restaurants)

    # Insert dish data
    if dishes:
        db["dishes"].insert_many(dishes)

    # Create indexes
    db["restaurants"].create_index("id", unique=True)
    db["restaurants"].create_index("city")
    db["restaurants"].create_index("cuisine")

    db["dishes"].create_index("id", unique=True)
    db["dishes"].create_index("restaurant_id")
    db["dishes"].create_index("price")
    db["dishes"].create_index("veg_type")

    print("\nDATA IMPORT COMPLETED")
    print("Restaurants:", db["restaurants"].count_documents({}))
    print("Dishes:", db["dishes"].count_documents({}))

    close_database()


if __name__ == "__main__":
    import_data()
