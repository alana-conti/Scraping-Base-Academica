from backend.database import connection, models
from sqlalchemy.orm import Session

def inspect_data():
    db = connection.SessionLocal()
    try:
        # Get count of records
        total = db.query(models.Publication).count()
        print(f"Total Publications: {total}")
        
        # Get count of records with populated fields
        with_ano = db.query(models.Publication).filter(models.Publication.ano.isnot(None)).count()
        with_ref = db.query(models.Publication).filter(models.Publication.referencia.isnot(None)).count()
        
        print(f"Publications with Ano: {with_ano}")
        print(f"Publications with Referencia: {with_ref}")
        
        # Sample data
        print("\n--- Sample Data (First 5) ---")
        pubs = db.query(models.Publication).limit(5).all()
        for p in pubs:
            print(f"ID: {p.id}")
            print(f"  Title: {p.titulo[:50]}...")
            print(f"  Ano: {p.ano}")
            print(f"  Referencia: {p.referencia[:50] if p.referencia else 'None'}...")
            print("-" * 30)
            
    except Exception as e:
        print(f"Error inspecting DB: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    inspect_data()
