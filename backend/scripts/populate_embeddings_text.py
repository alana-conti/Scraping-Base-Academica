from backend.database import connection, models
from sqlalchemy.orm import Session
import sys
import os

# Add the project root to sys.path to allow imports from backend
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

def populate_concatenated_text():
    print("Iniciando a criação da tabela e preenchimento dos dados concatenados...")
    
    # Initialize DB (creates the new table if it doesn't exist)
    connection.init_db()
    
    db = connection.SessionLocal()
    try:
        # Get all publications
        publications = db.query(models.Publication).all()
        total = len(publications)
        print(f"Total de publicações encontradas: {total}")
        
        count = 0
        for pub in publications:
            # Pula publicações sem resumo ou com resumos inválidos (mínimo 10 caracteres)
            resumo = (pub.resumo or "").strip()
            if not resumo or len(resumo) < 10:
                continue

            # Concatenation: 'título' + '.' + 'palavras-chave' + '.' + 'resumo'
            # Handling None values to avoid 'None' string in concatenation
            titulo = pub.titulo or ""
            palavras = pub.palavras_chave or ""
            resumo = pub.resumo or ""
            
            concatenado = f"{titulo}.{palavras}.{resumo}"
            
            # Check if embedding record already exists
            emb = db.query(models.PublicationEmbedding).filter(models.PublicationEmbedding.publication_id == pub.id).first()
            
            if not emb:
                emb = models.PublicationEmbedding(
                    publication_id=pub.id,
                    texto_concatenado=concatenado
                )
                db.add(emb)
            else:
                emb.texto_concatenado = concatenado
            
            count += 1
            if count % 100 == 0:
                db.commit()
                print(f"Processado: {count}/{total}")
        
        db.commit()
        print(f"Sucesso! {count} registros processados.")
        
    except Exception as e:
        db.rollback()
        print(f"Erro ao processar dados: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    populate_concatenated_text()
