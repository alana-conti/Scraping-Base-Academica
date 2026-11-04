"""Backfill offline do cache topológico persistido.

Roda o pipeline de `topology.service.get_topology_data` uma vez por combo
(engine, dataset) e grava o resultado em:
- 1 linha em `topology_analysis_runs` (parâmetros + centroide global em JSON
  + N de vetores + thresholds p20/p80 do IPG bruto), e
- N linhas em `publication_topology_cache` (IPG = centralidade_global e
  demais métricas por publicação).

Chama `compute_topology_data_uncached` (sem nenhum dos caches de processo
de `@topology_cached`): o writer precisa refletir o estado atual do banco, nunca um
snapshot em cache no processo.

Usado por `backend/scripts/build_topology_cache.py` (primeiro preenchimento)
e pelo hook pós-coleta em `collect_ai_batch_results.py` (rebuild automático).
"""
import json
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy.orm import Session

from ..database import models
from .service import get_topology_data, compute_topology_data_uncached

DEFAULT_COMBOS: List[Tuple[str, str]] = [("ai", "completo"), ("tfidf", "completo")]
_BULK_BATCH = 500


def _fresh_topology_data(db: Session, **kwargs) -> Dict[str, Any]:
    """Pipeline sempre fresco — ignora o TTLCache de processo."""
    return compute_topology_data_uncached(db, **kwargs)


def _runs_query(
    db: Session,
    engine: str,
    dataset: str,
    k: int,
    threshold_method: str,
):
    """Query-base dos runs de uma tupla (engine, dataset, k, método), mais recentes primeiro."""
    return (
        db.query(models.TopologyAnalysisRun)
        .filter(
            models.TopologyAnalysisRun.engine == engine,
            models.TopologyAnalysisRun.dataset == dataset,
            models.TopologyAnalysisRun.k_neighbors == k,
            models.TopologyAnalysisRun.threshold_method == threshold_method,
        )
        .order_by(models.TopologyAnalysisRun.id.desc())
    )


def latest_run(
    db: Session,
    engine: str,
    dataset: str,
    k: int,
    threshold_method: str,
) -> Optional[models.TopologyAnalysisRun]:
    return _runs_query(db, engine, dataset, k, threshold_method).first()


def prune_old_runs(
    db: Session,
    engine: str,
    dataset: str,
    k: int,
    threshold_method: str,
    keep_runs: int,
) -> int:
    """Mantém só os `keep_runs` runs mais recentes da tupla; retorna nº removidos."""
    runs = _runs_query(db, engine, dataset, k, threshold_method).all()
    doomed = runs[keep_runs:]
    for run in doomed:
        db.query(models.PublicationTopologyCache).filter(
            models.PublicationTopologyCache.run_id == run.id
        ).delete(synchronize_session=False)
        db.query(models.TopologyAnalysisRun).filter(
            models.TopologyAnalysisRun.id == run.id
        ).delete(synchronize_session=False)
    return len(doomed)


def build_single_run(
    db: Session,
    engine: str,
    dataset: str,
    k: int = 10,
    threshold_method: str = "mean",
    force: bool = False,
    keep_runs: int = 3,
) -> Dict[str, Any]:
    """Computa 1 combo e persiste run + cache. Idempotente sem `force`."""
    if not force and latest_run(db, engine, dataset, k, threshold_method) is not None:
        return {
            "status": "skipped",
            "engine": engine,
            "dataset": dataset,
            "message": "run já existe para a tupla (use force=True para recomputar)",
        }

    t0 = time.monotonic()
    topo = _fresh_topology_data(
        db, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method
    )
    metadata = topo.get("metadata") or []
    if not metadata:
        return {
            "status": "empty",
            "engine": engine,
            "dataset": dataset,
            "message": "nenhum vetor encontrado — run não criado",
        }

    centralities = np.asarray(topo.get("centralities", []), dtype=float)
    p20, p80 = (float(v) for v in np.percentile(centralities, [20, 80]))
    centroid = np.asarray(topo.get("global_centroid", []), dtype=float)
    centroid_json = (
        json.dumps([float(x) for x in centroid.ravel()]) if centroid.size else None
    )

    run = models.TopologyAnalysisRun(
        engine=engine,
        dataset=dataset,
        k_neighbors=k,
        threshold_method=threshold_method,
        global_centroid=centroid_json,
        embedding_count=len(metadata),
        p20_ipg=p20,
        p80_ipg=p80,
    )
    db.add(run)
    db.flush()  # obtém run.id sem commitar

    rows = [
        {
            "run_id": run.id,
            "publication_id": item["id"],
            "centralidade_global": float(item.get("centralidade_global", item.get("ipg", 0.0))),
            "centralidade_percentil": float(item.get("centralidade_percentil", 0.0)),
            "densidade_local": float(item.get("densidade_local", 0.0)),
            "integracao": float(item.get("integracao", 0.0)),
            "homofilia": float(item.get("homofilia", 0.0)),
            "tipologia_quadrante": item.get("tipologia_quadrante", "indeterminado"),
        }
        for item in metadata
    ]
    for i in range(0, len(rows), _BULK_BATCH):
        db.bulk_insert_mappings(models.PublicationTopologyCache, rows[i : i + _BULK_BATCH])

    pruned = prune_old_runs(db, engine, dataset, k, threshold_method, keep_runs)
    db.commit()

    return {
        "status": "built",
        "engine": engine,
        "dataset": dataset,
        "run_id": run.id,
        "publications": len(rows),
        "p20_ipg": round(p20, 6),
        "p80_ipg": round(p80, 6),
        "pruned_runs": pruned,
        "elapsed_s": round(time.monotonic() - t0, 1),
    }


def build_runs(
    db: Session,
    combos: Optional[List[Tuple[str, str]]] = None,
    k: int = 10,
    threshold_method: str = "mean",
    force: bool = False,
    keep_runs: int = 3,
) -> List[Dict[str, Any]]:
    """Roda o backfill para todos os combos (padrão: ai/completo + tfidf/completo)."""
    return [
        build_single_run(
            db,
            engine=engine,
            dataset=dataset,
            k=k,
            threshold_method=threshold_method,
            force=force,
            keep_runs=keep_runs,
        )
        for engine, dataset in (combos or DEFAULT_COMBOS)
    ]
