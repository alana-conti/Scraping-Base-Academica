from backend.database import models, connection, dtos
from sqlalchemy.orm import Session, joinedload

def verify_direct():
    db = connection.SessionLocal()
    try:
        # Load one publication with its relationships
        pub = db.query(models.Publication).options(
            joinedload(models.Publication.ppg).joinedload(models.PPG.universities)
        ).first()
        
        if not pub:
            print("No publication found in database.")
            return

        print(f"Publication found: {pub.titulo}")
        
        # Manually map as in the route
        pub_dict = {c.name: getattr(pub, c.name) for c in pub.__table__.columns}
        ppg_name = pub.ppg.nome_programa if pub.ppg else "N/A"
        uni_name = pub.ppg.universities[0].name if pub.ppg and pub.ppg.universities else "N/A"
        
        pub_dict["ppg"] = ppg_name
        pub_dict["universidade"] = uni_name
        
        dto = dtos.PublicationDTO(**pub_dict)
        print("DTO created successfully!")
        print(f"DTO University: {dto.universidade}")
        print(f"DTO PPG: {dto.ppg}")
        
    except Exception as e:
        print(f"Verification error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    verify_direct()
