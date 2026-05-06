from backend.database import connection, models
from backend.utils.nlp_processor import NLPProcessor
from sqlalchemy.orm import Session
import sys
import os
import json

# Add the project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

def run_nlp_pipeline():
    print("Iniciando o processamento de PLN (Tokenização, Stopwords, Lematização)...")
    
    db = connection.SessionLocal()
    print("Conectado ao banco de dados. Carregando processador NLP...")
    processor = NLPProcessor()
    print("Processador carregado com sucesso.")
    
    try:
        # Get all records from publication_embeddings
        embeddings_records = db.query(models.PublicationEmbedding).all()
        total = len(embeddings_records)
        print(f"Total de registros para processar: {total}")
        
        count = 0
        for rec in embeddings_records:
            # Skip if already processed (optional, but good for resuming)
            # if rec.lematizacao:
            #     count += 1
            #     continue

            # Apply NLP processing to the concatenated text
            results = processor.preprocess(rec.texto_concatenado)
            
            # Update record
            rec.tokenizacao = results["tokenizacao"]
            rec.stopwords_simbolos = results["stopwords_simbolos"]
            rec.lematizacao = results["lematizacao"]
            
            count += 1
            if count % 10 == 0: # More frequent updates
                db.commit()
                print(f"Processado: {count}/{total}")
        
        db.commit()
        print(f"Processamento de PLN concluído para {count} registros.")
        
        # Opcional: Aqui poderíamos disparar a geração de TF-IDF para 'vetorizacao_tf_idf'
        # Mas vamos primeiro garantir que o pré-processamento está correto.
        
    except Exception as e:
        db.rollback()
        print(f"Erro durante o processamento: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    run_nlp_pipeline()
