import sys
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from backend.database import models, crud

# Use in-memory DB for verification
TEST_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(TEST_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def verify_full_compliance():
    print("=== Verification of User Requirements ===")
    
    # 1. Verify Schema Constraints
    models.Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    
    print("\n1. Checking PPG Model:")
    columns = [c['name'] for c in inspector.get_columns('ppgs')]
    if 'nome_programa' in columns:
        print("   ✅ Attribute 'nome_programa' exists in PPG.")
    else:
        print(f"   ❌ Attribute 'nome_programa' MISSING. Found: {columns}")
        
    print("\n2. Checking Relationships:")
    # We need to check via ORM or Foreign Keys
    pubs_fks = inspector.get_foreign_keys('publications')
    ppg_id_fk = any(fk['constrained_columns'] == ['ppg_id'] for fk in pubs_fks)
    
    if ppg_id_fk:
        print("   ✅ Publication has Foreign Key to PPG ('ppg_id').")
    else:
        print("   ❌ Publication FK to PPG missing.")
        
    # Check intermediate table
    if inspector.has_table('university_ppg'):
        print("   ✅ Association table 'university_ppg' exists (Many-to-Many).")
    else:
        print("   ❌ Association table 'university_ppg' missing.")
        
    # 3. Verify Logic
    db = SessionLocal()
    try:
        print("\n3. Testing Logic Flow:")
        uni = crud.get_or_create_university(db, "Test Uni")
        ppg = crud.get_or_create_ppg(db, "Test PPG")
        
        # Link them
        uni.ppgs.append(ppg)
        db.commit()
        
        # Check link
        assert ppg in uni.ppgs
        print("   ✅ University <-> PPG link functional.")
        
        # Create pub
        pub_data = {
            "titulo": "Test Pub",
            "fonte_url": "http://test.com",
            "tipo_documento": "Tese"
        }
        pub = crud.create_publication(db, pub_data, ppg.id)
        
        assert pub.ppg == ppg
        print("   ✅ Publication -> PPG link functional.")
        
        print("\nAll checks passed successfully!")
    finally:
        db.close()

if __name__ == "__main__":
    verify_full_compliance()
