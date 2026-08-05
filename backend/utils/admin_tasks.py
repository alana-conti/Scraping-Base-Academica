import os
import json
from datetime import datetime
from sqlalchemy.orm import Session
from ..database import models, connection, crud
from .ai_handler import AIHandler


def run_scraping_task(db: Session):
    """
    Executa o processo de scraping para os scrapers configurados.
    Nota: Em um ambiente real, isso deveria ser uma BackgroundTask.
    """
    print(f"[{datetime.now()}] Iniciando tarefa de scraping...")
    return {"status": "success", "message": "Scraping iniciado em segundo plano."}


def start_openai_batch(
    db: Session, university_name: str = None, limit: int = None, mode: str = "completo"
):
    ai = AIHandler()
    if not ai.client:
        return {
            "status": "error",
            "message": "Cliente OpenAI não configurado. Verifique o .env.",
        }

    # 1. Escolher o modelo correto de acordo com o modo
    if mode == "reduzido":
        model_cls = models.PublicationEmbeddingReduzido
    else:
        model_cls = models.PublicationEmbedding

    # 2. Buscar registros pendentes de embeddings de IA
    query = (
        db.query(model_cls)
        .join(models.Publication, models.Publication.id == model_cls.publication_id)
        .join(models.PPG, models.PPG.id == models.Publication.ppg_id)
        .join(models.University, models.University.id == models.PPG.university_id)
        .filter((model_cls.embeddings_ia == None) | (model_cls.embeddings_ia == ""))
    )

    if university_name:
        query = query.filter(models.University.name == university_name)

    if limit:
        query = query.limit(limit)

    pending = query.all()

    if not pending:
        return {
            "status": "info",
            "message": f"Nenhum registro pendente de embeddings de IA no modo '{mode}' {'para ' + university_name if university_name else ''}.",
        }

    # 3. Preparar dados: usar texto_concatenado_simples no reduzido, texto_concatenado no completo
    if mode == "reduzido":
        data_list = [{"id": r.id, "text": r.texto_concatenado_simples} for r in pending]
    else:
        data_list = [{"id": r.id, "text": r.texto_concatenado} for r in pending]

    # 4. Criar e enviar lote
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"batch_input{'_reduzido' if mode == 'reduzido' else ''}_{timestamp}.jsonl"
    file_path = ai.create_batch_file(data_list, filename=filename)

    batch_job = ai.start_batch_job(file_path)

    db_job = crud.create_batch_job(
        db,
        job_type="embeddings",
        openai_batch_id=batch_job.id,
        model_used="text-embedding-3-large",
        request_count_total=len(pending),
        batch_file_path=AIHandler.get_submitted_batch_reference(file_path),
    )
    AIHandler.cleanup_batch_file(file_path)
    return {
        "status": "success",
        "message": f"Job de lote enviado para OpenAI no modo '{mode}'.",
        "batch_id": batch_job.id,
        "batch_job_id": db_job.id,
        "count": len(pending),
    }


def collect_openai_batch(
    db: Session, batch_id: str = None, mode: str = None, batch_job_id: int = None
):
    if not batch_id and batch_job_id:
        job_row = (
            db.query(models.BatchJob).filter(models.BatchJob.id == batch_job_id).first()
        )
        if job_row:
            batch_id = job_row.openai_batch_id

    if not batch_id:
        return {"status": "error", "message": "Nenhum ID de lote encontrado."}

    if not mode:
        if batch_job_id:
            job_row = (
                db.query(models.BatchJob)
                .filter(models.BatchJob.id == batch_job_id)
                .first()
            )
            if (
                job_row
                and job_row.batch_file_path
                and "reduzido" in (job_row.batch_file_path or "")
            ):
                mode = "reduzido"
            else:
                mode = "completo"
        else:
            mode = "completo"

    ai = AIHandler()
    job = ai.check_batch_status(batch_id)

    if job.status == "completed":
        output_file_id = job.output_file_id
        results_jsonl = ai.get_batch_results(output_file_id)

        # Escolher a tabela correta para salvar
        if mode == "reduzido":
            model_cls = models.PublicationEmbeddingReduzido
        else:
            model_cls = models.PublicationEmbedding

        success_count = 0
        for line in results_jsonl:
            if not line.strip():
                continue
            res = json.loads(line)
            custom_id = res.get("custom_id")
            if not custom_id or "response" not in res:
                continue

            db_id = int(custom_id.replace("pub_", ""))
            response_body = res["response"].get("body", {})
            if "data" in response_body and len(response_body["data"]) > 0:
                embedding = response_body["data"][0]["embedding"]
                record = db.query(model_cls).filter(model_cls.id == db_id).first()
                if record:
                    record.embeddings_ia = json.dumps(embedding)
                    success_count += 1

        db.commit()
        if batch_job_id:
            crud.update_batch_job_status(db, batch_job_id, "collected")
        return {
            "status": "success",
            "message": f"Resultados coletados no modo '{mode}'. {success_count} registros atualizados.",
        }

    if batch_job_id:
        crud.update_batch_job_status(db, batch_job_id, job.status)
    return {
        "status": "info",
        "message": f"Job no modo '{mode}' ainda em status: {job.status}",
        "status_raw": job.status,
    }


def get_batch_status(batch_id: str = None, batch_job_id: int = None):
    if not batch_id and batch_job_id:
        from ..database.connection import SessionLocal

        db_session = SessionLocal()
        try:
            job_row = (
                db_session.query(models.BatchJob)
                .filter(models.BatchJob.id == batch_job_id)
                .first()
            )
            if job_row:
                batch_id = job_row.openai_batch_id
        finally:
            db_session.close()

    if not batch_id:
        return {"status": "none", "message": "Nenhum lote ativo."}

    ai = AIHandler()
    try:
        job = ai.check_batch_status(batch_id)
        return {
            "status": job.status,
            "id": job.id,
            "created_at": str(datetime.fromtimestamp(job.created_at))
            if job.created_at
            else None,
            "completed_at": str(datetime.fromtimestamp(job.completed_at))
            if job.completed_at
            else None,
            "request_counts": job.request_counts.dict() if job.request_counts else None,
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


def calculate_ai_analytics(db: Session, mode: str = None):
    """
    Calcula a similaridade de cosseno (relevância em relação ao centroide)
    e as coordenadas 3D (PCA) para os embeddings de IA.
    """
    import numpy as np
    from sklearn.decomposition import PCA
    from sklearn.metrics.pairwise import cosine_similarity

    if not mode:
        mode = "completo"

    # Escolher a tabela correta para análise
    if mode == "reduzido":
        model_cls = models.PublicationEmbeddingReduzido
    else:
        model_cls = models.PublicationEmbedding

    try:
        # 1. Buscar registros com embeddings de IA
        records = (
            db.query(model_cls)
            .filter(model_cls.embeddings_ia.isnot(None), model_cls.embeddings_ia != "")
            .all()
        )

        if not records:
            return {
                "status": "info",
                "message": f"Nenhum embedding de IA encontrado no modo '{mode}' para processar.",
            }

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
            "message": f"Análise de IA no modo '{mode}' concluída para {len(records)} registros.",
            "variance_explained": f"{np.sum(pca.explained_variance_ratio_):.2%}",
        }
    except Exception as e:
        db.rollback()
        return {
            "status": "error",
            "message": f"Erro no processamento analítico no modo '{mode}': {str(e)}",
        }
