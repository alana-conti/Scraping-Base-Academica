import sqlite3
import os

# Create database in the root project folder
DB_PATH = os.path.join(os.getcwd(), "academic_data.db")
print(f"Connecting to: {DB_PATH}")

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Script kept with examples in case we need to add more columns to the database in the future
columns_to_add = {
    "referencia": "TEXT",
    "coorientador": "TEXT DEFAULT 'N/A'",
    "ano": "INTEGER"
}

for col, dtype in columns_to_add.items():
    try:
        cursor.execute(f"ALTER TABLE publications ADD COLUMN {col} {dtype}")
        print(f"Column '{col}' added successfully.")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            print(f"Column '{col}' already exists.")
        else:
            print(f"Error adding column '{col}': {e}")

conn.commit()
conn.close()
