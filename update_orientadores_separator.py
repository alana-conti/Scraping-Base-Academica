from backend.database.connection import SessionLocal
from backend.database import models

def fix_orientadores_separators():
    db = SessionLocal()
    try:
        publications = db.query(models.Publication).all()
        updated_count = 0
        for pub in publications:
            changed = False
            
            if pub.orientador and ',' in pub.orientador:
                pub.orientador = pub.orientador.replace(',', ';')
                changed = True
                
            if pub.coorientador and ',' in pub.coorientador:
                pub.coorientador = pub.coorientador.replace(',', ';')
                changed = True
                
            if changed:
                updated_count += 1
                
        db.commit()
        print(f"Atualizadas {updated_count} publicações com sucesso. Substituída ',' por ';' nos campos orientador e coorientador.")
    except Exception as e:
        print(f"Erro ao atualizar separadores: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    fix_orientadores_separators()
