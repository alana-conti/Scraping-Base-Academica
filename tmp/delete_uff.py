import sys
import os

# Add the project root to sys.path
sys.path.append(os.getcwd())

from backend.database import models, connection
from sqlalchemy.orm import Session

def delete_uff_publications():
    db = connection.SessionLocal()
    try:
        # Find UFF university
        # Try both "UFF" and "UNIVERSIDADE FEDERAL FLUMINENSE" to be safe
        uff = db.query(models.University).filter(
            (models.University.name == "UFF") | 
            (models.University.name == "UNIVERSIDADE FEDERAL FLUMINENSE")
        ).first()
        
        if uff:
            print(f"Found University: {uff.name} (ID: {uff.id})")
            # Find PPGs for UFF
            ppgs = db.query(models.PPG).filter(models.PPG.university_id == uff.id).all()
            ppg_ids = [ppg.id for ppg in ppgs]
            
            if ppg_ids:
                print(f"Found {len(ppg_ids)} PPGs for UFF.")
                # Delete publications
                num = db.query(models.Publication).filter(models.Publication.ppg_id.in_(ppg_ids)).delete(synchronize_session=False)
                db.commit()
                print(f"Deleted {num} publications for UFF.")
            else:
                print("No PPGs found for UFF.")
        else:
            print("University UFF not found in database.")
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    delete_uff_publications()
