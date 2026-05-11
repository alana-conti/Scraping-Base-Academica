import os
import json
from datetime import datetime
from sqlalchemy.orm import Session
from ..database import models, connection
from .ai_handler import AIHandler

def run_scraping_task(db: Session):
    """
    Executa o processo de scraping para os scrapers configurados.
    Nota: Em um ambiente real, isso deveria ser uma BackgroundTask.
    """
    # Exemplo simplificado de como disparar scrapers
    # Para fins de demonstração, vamos apenas registrar no log
    print(f"[{datetime.now()}] Iniciando tarefa de scraping...")
    # Aqui entraria a lógica de loop pelos scrapers em SCRAPERS
    return {"status": "success", "message": "Scraping iniciado em segundo plano."}

def start_openai_batch(db: Session, university_name: str = None, limit: int = None):
    ai = AIHandler()
    
    # 1. Buscar registros pendentes com join na publicação -> PPG -> University para filtrar por nome
    query = db.query(models.PublicationEmbedding).join(
        models.Publication, models.Publication.id == models.PublicationEmbedding.publication_id
    ).join(
        models.PPG, models.PPG.id == models.Publication.ppg_id
    ).join(
        models.University, models.University.id == models.PPG.university_id
    ).filter(
        (models.PublicationEmbedding.embeddings_ia == None) | 
        (models.PublicationEmbedding.embeddings_ia == '')
    )
    
    if university_name:
        query = query.filter(models.University.name == university_name)
        
    if limit:
        query = query.limit(limit)
        
    pending = query.all()
    
    if not pending:
        return {"status": "info", "message": f"Nenhum registro pendente de embeddings de IA {'para ' + university_name if university_name else ''}."}

    # 2. Preparar dados
    data_list = [{"id": r.id, "text": r.texto_concatenado} for r in pending]
    
    # 3. Criar e enviar lote
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"batch_input_{timestamp}.jsonl"
    file_path = ai.create_batch_file(data_list, filename=filename)
    
    batch_job = ai.start_batch_job(file_path)
    
    # Salva o ID localmente
    with open("last_batch_id.txt", "w") as f:
        f.write(batch_job.id)
        
    return {
        "status": "success", 
        "message": "Job de lote enviado para OpenAI.",
        "batch_id": batch_job.id,
        "count": len(pending)
    }

def collect_openai_batch(db: Session, batch_id: str = None):
    if not batch_id:
        if os.path.exists("last_batch_id.txt"):
            with open("last_batch_id.txt", "r") as f:
                batch_id = f.read().strip()
        else:
            return {"status": "error", "message": "Nenhum ID de lote encontrado."}

    ai = AIHandler()
    job = ai.check_batch_status(batch_id)
    
    if job.status == "completed":
        output_file_id = job.output_file_id
        results_jsonl = ai.get_batch_results(output_file_id)
        
        success_count = 0
        for line in results_jsonl:
            if not line.strip(): continue
            res = json.loads(line)
            custom_id = res.get("custom_id")
            if not custom_id or "response" not in res: continue
            
            db_id = int(custom_id.replace("pub_", ""))
            response_body = res["response"].get("body", {})
            if "data" in response_body and len(response_body["data"]) > 0:
                embedding = response_body["data"][0]["embedding"]
                record = db.query(models.PublicationEmbedding).filter(models.PublicationEmbedding.id == db_id).first()
                if record:
                    record.embeddings_ia = json.dumps(embedding)
                    success_count += 1
        
        db.commit()
        return {"status": "success", "message": f"Resultados coletados. {success_count} registros atualizados."}
    
    return {"status": "info", "message": f"Job ainda em status: {job.status}", "status_raw": job.status}

def get_batch_status(batch_id: str = None):
    if not batch_id:
        if os.path.exists("last_batch_id.txt"):
            with open("last_batch_id.txt", "r") as f:
                batch_id = f.read().strip()
        else:
            return {"status": "none", "message": "Nenhum lote ativo."}
            
    ai = AIHandler()
    try:
        job = ai.check_batch_status(batch_id)
        return {
            "status": job.status,
            "id": job.id,
            "created_at": str(datetime.fromtimestamp(job.created_at)) if job.created_at else None,
            "completed_at": str(datetime.fromtimestamp(job.completed_at)) if job.completed_at else None,
            "request_counts": job.request_counts.dict() if job.request_counts else None
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

def calculate_ai_analytics(db: Session):
    """
    Calcula a similaridade de cosseno (relevância em relação ao centroide) 
    e as coordenadas 3D (PCA) para os embeddings de IA.
    """
    import numpy as np
    from sklearn.decomposition import PCA
    from sklearn.metrics.pairwise import cosine_similarity
    
    try:
        # 1. Buscar registros com embeddings de IA
        records = db.query(models.PublicationEmbedding).filter(
            models.PublicationEmbedding.embeddings_ia.isnot(None),
            models.PublicationEmbedding.embeddings_ia != ''
        ).all()
        
        if not records:
            return {"status": "info", "message": "Nenhum embedding de IA encontrado para processar."}
            
        # 2. Converter JSON para matriz numpy
        vectors = []
        for r in records:
            vectors.append(json.loads(r.embeddings_ia))
            
        X = np.array(vectors)
        
        # 3. Calcular Centroide e Similaridade de Cosseno (Relevância)
        centroid = np.mean(X, axis=0).reshape(1, -1)
        similarities = cosine_similarity(X, centroid).flatten()
        
        # 4. Redução para 3D via PCA
        pca = PCA(n_components=3, random_state=42)
        coords_3d = pca.fit_transform(X)
        
        # 5. Salvar no banco
        for i, rec in enumerate(records):
            rec.similaridade_cos_embeddings_ia = str(float(similarities[i]))
            rec.coordenadas_embeddings_ia = json.dumps(coords_3d[i].tolist())
            
        db.commit()
        
        return {
            "status": "success", 
            "message": f"Análise de IA concluída para {len(records)} registros.",
            "variance_explained": f"{np.sum(pca.explained_variance_ratio_):.2%}"
        }
    except Exception as e:
        db.rollback()
        return {"status": "error", "message": f"Erro no processamento analítico: {str(e)}"}
