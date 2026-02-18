from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.database import models, crud

# Use in-memory DB for verification
TEST_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(TEST_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def verify_schema_logic():
    print("1. Creating tables in test DB...")
    models.Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        print("2. Creating University (FURB)...")
        uni = crud.get_or_create_university(db, "FURB", "Sul")
        assert uni.id is not None
        
        print("3. Creating PPG (Desenvolvimento Regional)...")
        ppg = crud.get_or_create_ppg(db, "Programa de Pós Graduação em Desenvolvimento Regional")
        assert ppg.id is not None
        
        print("4. Linking University and PPG...")
        uni.ppgs.append(ppg)
        db.commit()
        
        # Verify link
        assert ppg in uni.ppgs
        assert uni in ppg.universities
        print("   Link verified.")
        
        print("5. Creating Publication linked to PPG...")
        pub_data = {
            "titulo": "Test Publication",
            "fonte_url": "http://example.com/test",
            "tipo_documento": "Dissertação"
        }
        pub = crud.create_publication(db, pub_data, ppg.id)
        
        # Verify publication link
        assert pub.ppg_id == ppg.id
        assert pub.ppg == ppg
        assert ppg.publications[0] == pub
        print("   Publication link verified.")
        
        print("\n✅ Verification SUCCESS for new schema!")
        
    except Exception as e:
        print(f"\n❌ Verification FAILED: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    verify_schema_logic()
