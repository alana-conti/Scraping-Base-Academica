from backend.database import connection, models
from sqlalchemy.orm import Session
from sklearn.decomposition import PCA
from sklearn.metrics.pairwise import cosine_similarity
import sys
import os
import json
import numpy as np

# Add the project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

def generate_3d_and_relevance():
    print("Iniciando a projeção 3D (PCA) e cálculo de relevância (Similaridade de Cosseno)...")
    
    db = connection.SessionLocal()
    
    try:
        # 1. Carregar registros com vetores TF-IDF (Chroma primeiro, SQLite legado)
        from backend.vectorstore import store as _vs

        rows = db.query(models.PublicationEmbedding).all()
        vec_map = _vs.resolve_vectors(
            db, dataset="completo", engine="tfidf",
            publication_ids=[r.publication_id for r in rows],
        )
        records = [r for r in rows if r.publication_id in vec_map]
        if not records:
            print("Nenhum vetor TF-IDF encontrado. Execute a geração de embeddings primeiro.")
            return

        # 2. Matriz numpy (ordem = records)
        print(f"Carregando vetores de {len(records)} publicações...")
        vectors = [vec_map[r.publication_id] for r in records]
        
        X = np.array(vectors)
        print(f"Matriz de vetores pronta: {X.shape}")
        
        # 3. Calcular Centroide Global e Similaridade de Cosseno (Relevância)
        print("Calculando centroide e similaridade de cosseno...")
        centroid = np.mean(X, axis=0).reshape(1, -1)
        similarities = cosine_similarity(X, centroid).flatten()
        
        # 4. Redução para 3D via PCA
        print("Calculando coordenadas 3D via PCA...")
        pca = PCA(n_components=3, random_state=42)
        coords_3d = pca.fit_transform(X)
        
        # 5. Salvar no banco de dados
        print("Salvando resultados no banco de dados...")
        for i, rec in enumerate(records):
            # Salvar score de similaridade (relevância)
            rec.similaridade_cos_tf_idf = str(float(similarities[i]))
            
            # Salvar coordenadas 3D [X, Y, Z]
            coords = coords_3d[i].tolist()
            rec.coordenadas_tf_idf = json.dumps(coords)
            
            if (i + 1) % 500 == 0:
                db.commit()
                print(f"Processado: {i+1}/{len(records)}")
        
        db.commit()
        print(f"Sucesso! Projeção 3D e Similaridade concluídas para {len(records)} registros.")
        
        # Exibir variância explicada pelo PCA (curiosidade técnica)
        explained_variance = np.sum(pca.explained_variance_ratio_)
        print(f"Variância total explicada pelas 3 componentes: {explained_variance:.2%}")
        
    except Exception as e:
        db.rollback()
        print(f"Erro ao processar dados: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    generate_3d_and_relevance()
