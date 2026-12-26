from app.database.mongodb import connect_to_database

try:
    db = connect_to_database()

    print("Database Name:", db.name)
    print("Connection Test: SUCCESS")

except Exception as e:
    print("Connection Test: FAILED")
    print("Error:", e)