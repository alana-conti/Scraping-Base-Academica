from backend.database.connection import SessionLocal
from sqlalchemy import text

def force_wal():
    db = SessionLocal()
    try:
        print("Executando PRAGMA wal_checkpoint(TRUNCATE)...")
        db.execute(text("PRAGMA wal_checkpoint(TRUNCATE);"))
        db.commit()
        print("Finalizado com sucesso. WAL consolidado para a base.")
    except Exception as e:
        print("Erro ao executar script:", e)
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    force_wal()
