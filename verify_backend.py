from backend.database import connection, models
from backend.database.crud import get_or_create_university
from backend.database.models import Publication

def test_db_init():
    try:
        print("Initializing Database...")
        models.Base.metadata.create_all(bind=connection.engine)
        print("Database initialized.")
        
        db = connection.SessionLocal()
        print("Creating/Getting FURB university...")
        uni = get_or_create_university(db, "FURB", "Sul")
        print(f"University ID: {uni.id}, Name: {uni.name}")
        
        # Check if we can query
        count = db.query(Publication).count()
        print(f"Current publications count: {count}")
        
        db.close()
        print("Verification successful!")
    except Exception as e:
        print(f"Verification failed: {e}")

if __name__ == "__main__":
    test_db_init()
