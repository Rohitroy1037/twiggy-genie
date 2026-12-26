import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")

client = None
database = None


def connect_to_database():
    global client, database

    if not MONGO_URI:
        raise ValueError("MONGO_URI is missing from .env")

    client = MongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000
    )

    client.admin.command("ping")

    database = client["twiggy_genie"]

    print("MongoDB connected successfully!")

    return database


def get_database():
    if database is None:
        raise RuntimeError("Database is not connected")

    return database


def close_database():
    global client, database

    if client:
        client.close()
        client = None
        database = None