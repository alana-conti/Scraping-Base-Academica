from backend.database import models, connection
from sqlalchemy.orm import Session

def normalize_type(raw_type):
    if not raw_type:
        return "N/A"
    
    raw_type_lower = raw_type.lower()
    
    # Mapping for Dissertação
    if any(keyword in raw_type_lower for keyword in ["disserta", "mestrado", "master"]):
        return "Dissertação"
    
    # Mapping for Tese
    if any(keyword in raw_type_lower for keyword in ["tese", "doutorado", "doctor"]):
        return "Tese"
    
    return raw_type

def run_normalization():
    db = connection.SessionLocal()
    try:
        publications = db.query(models.Publication).all()
        count = 0
        for pub in publications:
            old_type = pub.tipo_documento
            new_type = normalize_type(old_type)
            
            if old_type != new_type:
                pub.tipo_documento = new_type
                count += 1
        
        db.commit()
        print(f"Normalization complete. Applied to {count} records.")
    except Exception as e:
        print(f"Error during normalization: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    run_normalization()
