from backend.database import connection, models
from sqlalchemy.orm import Session
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
import sys
import os
import json
import numpy as np

# Add the project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

def generate_embeddings():
    print("Iniciando a geração de embeddings tradicionais (TF-IDF + LSA)...")
    
    db = connection.SessionLocal()
    
    try:
        # 1. Carregar todos os dados lematizados
        records = db.query(models.PublicationEmbedding).filter(models.PublicationEmbedding.lematizacao.isnot(None)).all()
        if not records:
            print("Nenhum dado lematizado encontrado. Execute o pipeline de PLN primeiro.")
            return
        
        texts = [r.lematizacao for r in records]
        ids = [r.id for r in records]
        
        print(f"Processando {len(texts)} documentos...")
        
        # 2. TF-IDF
        # Usamos n-gramas (1,1) pois já unimos as expressões compostas com underscore no pré-processamento
        vectorizer = TfidfVectorizer(max_features=5000, min_df=2)
        tfidf_matrix = vectorizer.fit_transform(texts)
        print(f"Matriz TF-IDF criada: {tfidf_matrix.shape}")
        
        # 3. Redução de Dimensionalidade (LSA - Latent Semantic Analysis)
        # Reduzimos para 300 dimensões para ter um vetor denso e "semântico"
        n_components = min(300, tfidf_matrix.shape[1] - 1)
        svd = TruncatedSVD(n_components=n_components, random_state=42)
        lsa_matrix = svd.fit_transform(tfidf_matrix)
        print(f"Redução LSA concluída: {lsa_matrix.shape}")
        
        # 4. Salvar no banco de dados (legado, se a coluna existir) + ChromaDB
        print("Salvando embeddings no banco de dados...")
        from backend.vectorstore import store as _vs

        for i, record_id in enumerate(ids):
            # Converter o vetor para lista JSON
            vector = lsa_matrix[i].tolist()

            # Buscar o registro e atualizar
            rec = db.query(models.PublicationEmbedding).get(record_id)
            pub = rec.publication if hasattr(rec, "publication") else None
            _vs.save_embedding(
                "tfidf", "completo", int(rec.publication_id), vector,
                document=getattr(rec, "texto_concatenado", None),
                metadata=_vs.build_metadata(pub, model_name="tfidf-lsa-300")
                if pub is not None else None,
                db_record=rec, model_name="tfidf-lsa-300",
            )
            
            if (i + 1) % 500 == 0:
                db.commit()
                print(f"Salvos: {i+1}/{len(ids)}")
        
        db.commit()
        print("Embeddings tradicionais gerados e salvos com sucesso.")
        
    except Exception as e:
        db.rollback()
        print(f"Erro ao gerar embeddings: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    generate_embeddings()
