"""Lookup de IPG no cache topológico persistido (request path).

`get_cached_ipg_map` substitui o pipeline full-dataset por página por:
1. último run da tupla (engine, dataset, k, threshold_method, balance_by)
   em `topology_analysis_runs`;
2. 1× SELECT em `publication_topology_cache` com `IN (ids da página)`;
3. fallback para pubs sem linha no run (embeddings novos após o run):
   1 embedding por PK + cosseno contra o `global_centroid` armazenado (ms).

Sem nenhum run no banco, cai no comportamento legado (pipeline full via
`get_topology_data`, filtrado pelos ids) — correto, porém lento. É o que
mantém ambientes sem backfill (ex.: testes) funcionando.

Nota: o fallback entrega IPG + zona (via p20/p80 do run); o percentil exato
da pub nova só existe após o próximo run.
"""
import json
from typing import Dict, List, Optional

import numpy as np
from sqlalchemy.orm import Session

from ..database import models
from .centrality import compute_cosine_similarity_to_centroid
from .service import get_topology_data


def zona_for_ipg(ipg: float, p20: Optional[float], p80: Optional[float]) -> str:
    """Zona núcleo/intermediário/periferia — mesmos cortes do pipeline (service.py)."""
    if p80 is not None and ipg >= p80:
        return "nucleo"
    if p20 is not None and ipg < p20:
        return "periferia"
    return "intermediario"


def _embedding_field(engine: str, dataset: str) -> str:
    if engine == "tfidf":
        return "vetorizacao_tf_idf_2gram" if dataset == "pares" else "vetorizacao_tf_idf"
    return "embeddings_ia"


def _fallback_ipg(
    db: Session,
    run: models.TopologyAnalysisRun,
    publication_ids: List[int],
    engine: str,
    dataset: str,
) -> Dict[int, float]:
    """IPG on-the-fly para pubs novas: cosseno vs centroide armazenado."""
    if not run.global_centroid:
        return {}
    try:
        centroid = np.asarray(json.loads(run.global_centroid), dtype=float)
    except (ValueError, TypeError):
        return {}
    if centroid.size == 0:
        return {}

    model_cls = (
        models.PublicationEmbeddingReduzido
        if dataset in ("reduzido", "pares")
        else models.PublicationEmbedding
    )
    # Dual-read: Chroma primeiro, SQLite legado p/ faltantes.
    from ..vectorstore import store as _vs

    try:
        vec_map = _vs.resolve_vectors(
            db, dataset=dataset, engine=engine, publication_ids=publication_ids
        )
    except Exception:
        vec_map = {}
    if not vec_map:
        # Fallback legado direto (Chroma desligado ou coleção vazia).
        field = _embedding_field(engine, dataset)
        column = getattr(model_cls, field, None)
        if column is None:
            return {}
        records = (
            db.query(model_cls.publication_id, column)
            .filter(model_cls.publication_id.in_(publication_ids))
            .filter(column.isnot(None), column != "")
            .all()
        )
        for pub_id, raw in records:
            try:
                vec_map[int(pub_id)] = json.loads(raw)
            except (ValueError, TypeError):
                continue
    out: Dict[int, float] = {}
    for pub_id, vec in vec_map.items():
        try:
            arr = np.asarray(vec, dtype=float).reshape(1, -1)
        except (ValueError, TypeError):
            continue
        sim = compute_cosine_similarity_to_centroid(arr, centroid)
        if sim.size:
            out[int(pub_id)] = float(round(float(sim[0]), 6))
    return out


def get_cached_ipg_map(
    db: Session,
    publication_ids: Optional[List[int]] = None,
    engine: str = "ai",
    dataset: str = "completo",
    k: int = 10,
    threshold_method: str = "mean",
    balance_by: Optional[str] = None,
) -> Dict[int, float]:
    """IPG via run persistido da tupla; sem run, legado com os mesmos params.

    O backfill atual (cache_builder.build_runs) só produz runs sem
    balanceamento (balance_by NULL) para ai/completo + tfidf/completo —
    outras tuplas caem no pipeline legado.
    """
    query = db.query(models.TopologyAnalysisRun).filter(
        models.TopologyAnalysisRun.engine == engine,
        models.TopologyAnalysisRun.dataset == dataset,
        models.TopologyAnalysisRun.k_neighbors == k,
        models.TopologyAnalysisRun.threshold_method == threshold_method,
    )
    if balance_by is None:
        query = query.filter(models.TopologyAnalysisRun.balance_by.is_(None))
    else:
        query = query.filter(models.TopologyAnalysisRun.balance_by == balance_by)
    run = query.order_by(models.TopologyAnalysisRun.id.desc()).first()
    if run is None:
        topo = get_topology_data(
            db, engine=engine, dataset=dataset, k=k, threshold_method=threshold_method
        )
        wanted = set(publication_ids) if publication_ids is not None else None
        return {
            item["id"]: float(item["ipg"])
            for item in topo.get("metadata", [])
            if wanted is None or item["id"] in wanted
        }

    query = db.query(
        models.PublicationTopologyCache.publication_id,
        models.PublicationTopologyCache.centralidade_global,
    ).filter(models.PublicationTopologyCache.run_id == run.id)
    if publication_ids is not None:
        query = query.filter(
            models.PublicationTopologyCache.publication_id.in_(list(publication_ids))
        )
    found = {int(pid): float(ipg) for pid, ipg in query.all()}

    if publication_ids is not None:
        missing = [i for i in publication_ids if i not in found]
        if missing:
            found.update(_fallback_ipg(db, run, missing, engine, dataset))
    return found
