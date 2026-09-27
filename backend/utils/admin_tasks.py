import os
import json
from datetime import datetime
from sqlalchemy.orm import Session
from ..database import models, connection, crud
from ..vectorstore import store as _vs
from .ai_handler import AIHandler


def _mode_engine_dataset(mode: str):
    """mode 'reduzido'|'completo' -> (model_cls, engine, dataset) p/ embeddings IA."""
    if mode == "reduzido":
        return models.PublicationEmbeddingReduzido, "ai", "reduzido"
    return models.PublicationEmbedding, "ai", "completo"


def _pending_embedding_rows(db: Session, model_cls, engine: str, dataset: str,
                            university_name: str = None, limit: int = None):
    """Linhas de embedding sem vetor: Chroma como fonte (fallback p/ coluna legada)."""
    from sqlalchemy.orm import joinedload

    query = (
        db.query(model_cls)
        .options(joinedload(model_cls.publication))
        .join(models.Publication, models.Publication.id == model_cls.publication_id)
        .join(models.PPG, models.PPG.id == models.Publication.ppg_id)
        .join(models.University, models.University.id == models.PPG.university_id)
    )
    if university_name:
        query = query.filter(models.University.name == university_name)

    legacy_col = _vs.sqlite_column_for(engine, dataset)
    use_legacy = hasattr(model_cls, legacy_col)
    if use_legacy:
        try:
            from ..vectorstore.client import count as _chroma_count

            if _chroma_count(engine, dataset) == 0:
                query = query.filter(
                    (getattr(model_cls, legacy_col) == None)
                    | (getattr(model_cls, legacy_col) == "")
                )
                if limit:
                    query = query.limit(limit)
                return query.all()
        except Exception:
            pass
        # Chroma tem dados: pendente = linha sem id no Chroma (cobre pré e pós-drop).
    if limit:
        # Limite aplicado após o diff (diff é barato: só ids do Chroma).
        rows = query.all()
    else:
        rows = query.all()
    try:
        have = _vs.existing_ids(engine, dataset)
    except Exception:
        have = set()
    pending = [r for r in rows if int(r.publication_id) not in have]
    if use_legacy and not have:
        # Chroma vazio e contagem falhou: filtra pela coluna legada em memória.
        pending = [r for r in pending if not getattr(r, legacy_col, None)]
    return pending[:limit] if limit else pending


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
    model_cls, _engine, _dataset = _mode_engine_dataset(mode)

    # 2. Buscar registros pendentes de embeddings de IA (Chroma como fonte)
    pending = _pending_embedding_rows(
        db, model_cls, _engine, _dataset, university_name, limit
    )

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
        model_cls, _engine, _dataset = _mode_engine_dataset(mode)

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
                    pub = record.publication
                    meta = _vs.build_metadata(pub) if pub is not None else None
                    doc = getattr(record, "texto_concatenado", None)
                    _vs.save_embedding(
                        _engine, _dataset, int(record.publication_id), embedding,
                        document=doc, metadata=meta, db_record=record,
                    )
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
    model_cls, _engine, _dataset = _mode_engine_dataset(mode)

    try:
        # 1. Buscar registros com embeddings de IA (Chroma primeiro, SQLite legado)
        rows = db.query(model_cls).all()
        vec_map = _vs.resolve_vectors(
            db, dataset=_dataset, engine=_engine,
            publication_ids=[r.publication_id for r in rows],
        )
        records = [r for r in rows if r.publication_id in vec_map]

        if not records:
            return {
                "status": "info",
                "message": f"Nenhum embedding de IA encontrado no modo '{mode}' para processar.",
            }

        # 2. Matriz numpy (ordem = records)
        vectors = [vec_map[r.publication_id] for r in records]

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
