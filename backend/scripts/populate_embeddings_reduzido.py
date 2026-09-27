import sys
import os
import json
import numpy as np
from sqlalchemy.orm import Session
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD, PCA
from sklearn.metrics.pairwise import cosine_similarity

# Add the project root to sys.path to allow imports from backend
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.database import connection, models
from backend.utils.nlp_processor import NLPProcessor

def populate_reduced_embeddings():
    print("=== ETAPA 1: Processamento de PNL (Tokenização, Stopwords, Lematização) ===")
    
    # Initialize DB (creates the new table if it doesn't exist)
    connection.init_db()

    # Colunas 2-gram fazem parte do schema baseline do Alembic;
    # sem migração ad-hoc aqui.

    db = connection.SessionLocal()
    print("Conectado ao banco de dados. Carregando processador NLP...")
    processor = NLPProcessor()
    print("Processador NLP carregado com sucesso.")
    
    # Extra stopwords requested by the user
    extra_stopwords = {
        "tese", "dissertação", "objetivo", "objetivos", "metodologia", 
        "resultados", "resultado", "hipótese", "hipóteses", "conclusão", "conclusões", 
        "pesquisa", "estudo", "análise"
    }
    print(f"Lista de stopwords adicionais a eliminar: {extra_stopwords}")
    
    try:
        # Get all publications
        publications = db.query(models.Publication).all()
        total = len(publications)
        print(f"Total de publicações encontradas: {total}")
        
        count = 0
        inserted = 0
        updated = 0
        
        for pub in publications:
            # Pula publicações sem resumo ou com resumos inválidos (mínimo 10 caracteres)
            resumo = (pub.resumo or "").strip()
            if not resumo or len(resumo) < 10:
                continue

            titulo = pub.titulo or ""
            palavras = pub.palavras_chave or ""
            resumo_texto = pub.resumo or ""
            
            concatenado = f"{titulo}.{palavras}.{resumo_texto}"
            concatenado_simples = f"{titulo}.{palavras}"
            
            # NLP preprocessing to get tokenizacao, stopwords_simbolos, and lematizacao
            results = processor.preprocess(concatenado)
            tokenizacao = results["tokenizacao"]
            std_stopwords_simbolos = results["stopwords_simbolos"]
            std_lematizacao = results["lematizacao"]
            
            # Filter out extra custom stopwords (case-insensitively)
            tokens_sw = std_stopwords_simbolos.split()
            filtered_tokens_sw = [t for t in tokens_sw if t.lower() not in extra_stopwords]
            stopwords_simbolos = " ".join(filtered_tokens_sw)
            
            tokens_lem = std_lematizacao.split()
            filtered_tokens_lem = [t for t in tokens_lem if t.lower() not in extra_stopwords]
            lematizacao = " ".join(filtered_tokens_lem)
            
            # Check if embedding record already exists in reduced table
            emb = db.query(models.PublicationEmbeddingReduzido).filter(
                models.PublicationEmbeddingReduzido.publication_id == pub.id
            ).first()
            
            if not emb:
                emb = models.PublicationEmbeddingReduzido(
                    publication_id=pub.id,
                    texto_concatenado=concatenado,
                    texto_concatenado_simples=concatenado_simples,
                    tokenizacao=tokenizacao,
                    stopwords_simbolos=stopwords_simbolos,
                    lematizacao=lematizacao
                )
                db.add(emb)
                inserted += 1
            else:
                emb.texto_concatenado = concatenado
                emb.texto_concatenado_simples = concatenado_simples
                emb.tokenizacao = tokenizacao
                emb.stopwords_simbolos = stopwords_simbolos
                emb.lematizacao = lematizacao
                updated += 1
            
            count += 1
            if count % 500 == 0:
                db.commit()
                print(f"PLN - Processado: {count}/{total} (Inseridos: {inserted}, Atualizados: {updated})")
        
        db.commit()
        print(f"Fim da Etapa 1. Total processado: {count}. Lematização concluída.")

        # ==========================================
        print("\n=== ETAPA 2: Vetorização TF-IDF + Redução LSA ===")
        
        # Load all populated lematizacao records in the reduced table
        records = db.query(models.PublicationEmbeddingReduzido).filter(
            models.PublicationEmbeddingReduzido.lematizacao.isnot(None)
        ).all()
        
        if not records:
            print("Nenhum dado lematizado encontrado na tabela reduzida!")
            return
            
        texts = [r.lematizacao for r in records]
        ids = [r.id for r in records]
        print(f"Vetorizando {len(texts)} documentos...")
        
        # TF-IDF Vectorizer (1-grams)
        vectorizer = TfidfVectorizer(max_features=5000, min_df=2)
        tfidf_matrix = vectorizer.fit_transform(texts)
        print(f"Matriz TF-IDF 1-gram criada: {tfidf_matrix.shape}")
        
        # TF-IDF Vectorizer (1-grams + 2-grams)
        vectorizer_2gram = TfidfVectorizer(max_features=5000, min_df=2, ngram_range=(1, 2))
        tfidf_matrix_2gram = vectorizer_2gram.fit_transform(texts)
        print(f"Matriz TF-IDF 2-gram criada: {tfidf_matrix_2gram.shape}")
        
        # LSA Dimensionality Reduction (Truncated SVD) for 1-grams
        n_components = min(300, tfidf_matrix.shape[1] - 1)
        print(f"Reduzindo para LSA ({n_components} componentes)...")
        svd = TruncatedSVD(n_components=n_components, random_state=42)
        lsa_matrix = svd.fit_transform(tfidf_matrix)
        print(f"Redução LSA concluída: {lsa_matrix.shape}")
        
        # LSA Dimensionality Reduction (Truncated SVD) for 2-grams
        n_components_2gram = min(300, tfidf_matrix_2gram.shape[1] - 1)
        print(f"Reduzindo para LSA 2-gram ({n_components_2gram} componentes)...")
        svd_2gram = TruncatedSVD(n_components=n_components_2gram, random_state=42)
        lsa_matrix_2gram = svd_2gram.fit_transform(tfidf_matrix_2gram)
        print(f"Redução LSA 2-gram concluída: {lsa_matrix_2gram.shape}")
        
        # Save LSA vectors (legado, se as colunas existirem) + ChromaDB
        print("Salvando vetores LSA (1-gram e 2-gram) no banco...")
        from backend.vectorstore import store as _vs

        for i, rec_id in enumerate(ids):
            vector = lsa_matrix[i].tolist()
            vector_2gram = lsa_matrix_2gram[i].tolist()
            rec = db.query(models.PublicationEmbeddingReduzido).get(rec_id)
            pub = rec.publication if hasattr(rec, "publication") else None
            meta = (
                _vs.build_metadata(pub, model_name="tfidf-lsa-300")
                if pub is not None
                else None
            )
            _vs.save_embedding(
                "tfidf", "reduzido", int(rec.publication_id), vector,
                document=getattr(rec, "texto_concatenado", None),
                metadata=meta, db_record=rec, model_name="tfidf-lsa-300",
            )
            meta_2 = (
                _vs.build_metadata(pub, model_name="tfidf-2gram-300")
                if pub is not None
                else None
            )
            _vs.save_embedding(
                "tfidf", "pares", int(rec.publication_id), vector_2gram,
                document=getattr(rec, "texto_concatenado", None),
                metadata=meta_2, db_record=None, model_name="tfidf-2gram-300",
            )
            # Escrita legada do 2-gram (coluna some após a migração; getattr blinda).
            if hasattr(rec, "vetorizacao_tf_idf_2gram"):
                try:
                    rec.vetorizacao_tf_idf_2gram = json.dumps(vector_2gram)
                except (ValueError, TypeError):
                    pass
            
            if (i + 1) % 500 == 0:
                db.commit()
                print(f"LSA Salvos: {i+1}/{len(ids)}")
                
        db.commit()
        print("Fim da Etapa 2. Vetorização LSA concluída.")
        
        # ==========================================
        print("\n=== ETAPA 3: Projeção 3D (PCA) e Relevância (Similaridade de Cosseno) ===")
        
        # Load all updated vectors (Chroma primeiro, SQLite legado)
        from backend.vectorstore import store as _vs

        _rows = db.query(models.PublicationEmbeddingReduzido).all()
        _ids = [r.publication_id for r in _rows]
        _map_1g = _vs.resolve_vectors(db, dataset="reduzido", engine="tfidf", publication_ids=_ids)
        _map_2g = _vs.resolve_vectors(db, dataset="pares", engine="tfidf", publication_ids=_ids)
        records = [r for r in _rows if r.publication_id in _map_1g and r.publication_id in _map_2g]

        print(f"Carregando {len(records)} vetores LSA...")
        vectors = [_map_1g[r.publication_id] for r in records]
        vectors_2gram = [_map_2g[r.publication_id] for r in records]
        X = np.array(vectors)
        X_2gram = np.array(vectors_2gram)
        print(f"Matriz de vetores 1-gram para PCA/Similaridade: {X.shape}")
        print(f"Matriz de vetores 2-gram para PCA/Similaridade: {X_2gram.shape}")
        
        # Centroid & Cosine Similarity
        print("Calculando centroide global e similaridade de cosseno...")
        centroid = np.mean(X, axis=0).reshape(1, -1)
        similarities = cosine_similarity(X, centroid).flatten()
        
        centroid_2gram = np.mean(X_2gram, axis=0).reshape(1, -1)
        similarities_2gram = cosine_similarity(X_2gram, centroid_2gram).flatten()
        
        # PCA to 3D
        print("Calculando projeção PCA para 3D...")
        pca = PCA(n_components=3, random_state=42)
        coords_3d = pca.fit_transform(X)
        explained_variance = np.sum(pca.explained_variance_ratio_)
        print(f"Variância total explicada pelas 3 componentes PCA (1-gram): {explained_variance:.2%}")
        
        pca_2gram = PCA(n_components=3, random_state=42)
        coords_3d_2gram = pca_2gram.fit_transform(X_2gram)
        explained_variance_2gram = np.sum(pca_2gram.explained_variance_ratio_)
        print(f"Variância total explicada pelas 3 componentes PCA (2-gram): {explained_variance_2gram:.2%}")
        
        # Save similarities and coordinates
        print("Salvando coordenadas 3D e similaridades no banco...")
        for i, rec in enumerate(records):
            rec.similaridade_cos_tf_idf = str(float(similarities[i]))
            rec.coordenadas_tf_idf = json.dumps(coords_3d[i].tolist())
            
            rec.similaridade_cos_tf_idf_2gram = str(float(similarities_2gram[i]))
            rec.coordenadas_tf_idf_2gram = json.dumps(coords_3d_2gram[i].tolist())
            
            if (i + 1) % 500 == 0:
                db.commit()
                print(f"PCA Salvos: {i+1}/{len(records)}")
                
        db.commit()
        print("Fim da Etapa 3. Projeção 3D e Similaridades concluídas.")
        print("=== PROCESSO COMPLETO REALIZADO COM SUCESSO! ===")
        
    except Exception as e:
        db.rollback()
        print(f"Erro durante o processamento: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    populate_reduced_embeddings()
