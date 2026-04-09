import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.database import models

# Configuração do Banco
DB_PATH = os.path.join(os.getcwd(), "academic_data.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def clear_ufrj_data():
    db = SessionLocal()
    try:
        # Encontrar a universidade UFRJ
        ufrj = db.query(models.University).filter(models.University.name == "UFRJ").first()
        if not ufrj:
            print("Nenhum dado da UFRJ encontrado para deletar.")
            return

        # Deletar todas as publicações vinculadas aos PPGs da UFRJ
        total_deleted = 0
        for ppg in ufrj.ppgs:
            count = db.query(models.Publication).filter(models.Publication.ppg_id == ppg.id).delete()
            total_deleted += count
        
        db.commit()
        print(f"Limpeza concluída! {total_deleted} publicações da UFRJ foram removidas.")
    except Exception as e:
        print(f"Erro na limpeza: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    clear_ufrj_data()
