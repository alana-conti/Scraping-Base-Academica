from backend.database.connection import SessionLocal
from backend.database import models
from sqlalchemy import func

def check_author_duplicates():
    db = SessionLocal()
    try:
        # Busca autores que possuem mais de uma publicação do mesmo tipo
        # Agrupando por autor e tipo
        duplicates = (
            db.query(
                models.Publication.autor,
                models.Publication.tipo_documento,
                func.count(models.Publication.id).label('count')
            )
            .group_by(models.Publication.autor, models.Publication.tipo_documento)
            .having(func.count(models.Publication.id) > 1)
            .all()
        )

        if not duplicates:
            print("Nenhuma duplicidade de autor e tipo encontrada.")
            return

        print(f"Encontradas {len(duplicates)} duplicidades potenciais (Autor + Tipo):\n")
        
        for author, pub_type, count in duplicates:
            if not author: continue
            
            print(f"Autor: {author} | Tipo: {pub_type} | Quantidade: {count}")
            
            # Detalhar as publicações para conferência
            pubs = (
                db.query(models.Publication)
                .filter(models.Publication.autor == author, models.Publication.tipo_documento == pub_type)
                .all()
            )
            
            for p in pubs:
                print(f"  - ID: {p.id} | Ano: {p.ano} | Título: {p.titulo[:100]}...")
            print("-" * 50)

    except Exception as e:
        print(f"Erro ao verificar duplicidades: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    check_author_duplicates()
