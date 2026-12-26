
import json
import csv
from pathlib import Path

DATASET_DIR = Path(__file__).parent / "dataset" / "twiggy_genie_v1"


def inspect_json(filename):
    file_path = DATASET_DIR / filename

    print("\n" + "=" * 60)
    print("FILE:", filename)
    print("=" * 60)

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    print("Data type:", type(data).__name__)

    if isinstance(data, list):
        print("Total records:", len(data))

        if data:
            print("\nFirst record:")
            print(json.dumps(data[0], indent=4, ensure_ascii=False))

            if isinstance(data[0], dict):
                print("\nAvailable fields:")
                print(list(data[0].keys()))

    elif isinstance(data, dict):
        print("Available keys:", list(data.keys()))
        print("\nSample data:")
        print(json.dumps(data, indent=4, ensure_ascii=False)[:3000])


def inspect_csv(filename):
    file_path = DATASET_DIR / filename

    print("\n" + "=" * 60)
    print("FILE:", filename)
    print("=" * 60)

    with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        print("Available columns:")
        print(reader.fieldnames)

        rows = list(reader)

        print("Total records:", len(rows))

        if rows:
            print("\nFirst record:")
            print(json.dumps(rows[0], indent=4, ensure_ascii=False))


if __name__ == "__main__":

    inspect_json("restaurants.json")
    inspect_json("dishes.json")
    inspect_json("intents.json")

    inspect_csv("restaurants.csv")
    inspect_csv("dishes.csv")
