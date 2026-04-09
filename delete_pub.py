import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backend.database.connection import SessionLocal
from backend.database.models import Publication

def delete_pub():
    db = SessionLocal()
    try:
        #pub = db.query(Publication).filter(Publication.id == 4608).first()
        #if pub:
            #print(f"Deletando publicação ID 4608: {pub.titulo}")
            #db.delete(pub)
            #db.commit()
            #print("Publicação 4608 deletada com sucesso.")
        #else:
            #print("Publicação 4608 não encontrada no banco.")
    except Exception as e:
        print(f"Erro ao deletar: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    delete_pub()
