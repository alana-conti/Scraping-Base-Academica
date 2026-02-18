import sqlite3
import os

# Create database in the root project folder
DB_PATH = os.path.join(os.getcwd(), "academic_data.db")
print(f"Connecting to: {DB_PATH}")

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

try:
    cursor.execute("ALTER TABLE publications ADD COLUMN coorientador VARCHAR DEFAULT 'N/A'")
    print("Column 'coorientador' added successfully.")
except sqlite3.OperationalError as e:
    print(f"Error adding column (might already exist): {e}")

conn.commit()
conn.close()
