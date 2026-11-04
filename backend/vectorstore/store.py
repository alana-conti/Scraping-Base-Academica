"""API de alto nível do vectorstore.

Leitura dual (Chroma primeiro, SQLite como fallback) e escrita dupla
(SQLite legado se a coluna existir + Chroma). Todo acesso a vetor denso
(/embeddings_ia|vetorizacao_tf_idf/) do app deve passar por aqui — nunca
por `json.loads(r.<coluna>)` direto.
"""

import json
from typing import Dict, Iterable, List, Optional

import numpy as np

from . import settings
from .client import get_collection


def chroma_id(publication_id: int) -> str:
    return f"pub_{int(publication_id)}"


def publication_id_from_chroma_id(cid: str) -> Optional[int]:
    try:
        return int(str(cid).replace("pub_", ""))
    except (ValueError, TypeError):
        return None


def is_available() -> bool:
    if not settings.CHROMA_ENABLED:
        return False
    try:
        import chromadb  # noqa: F401
    except ImportError:
        return False
    return True


def model_cls_for(dataset: str):
    """Classe SQLAlchemy da tabela de embeddings do dataset."""
    from ..database import models

    return (
        models.PublicationEmbeddingReduzido
        if dataset in ("reduzido", "pares")
        else models.PublicationEmbedding
    )


def sqlite_column_for(engine: str, dataset: str) -> str:
    engine, dataset = settings.normalize(engine, dataset)
    return settings.SQLITE_COLUMNS[(engine, dataset)]


def build_metadata(publication, model_name: Optional[str] = None) -> Dict:
    """Metadata de filtro p/ Chroma a partir de Publication (ppg/university opcionais)."""
    import os

    ppg = getattr(publication, "ppg", None)
    uni = getattr(ppg, "university", None) if ppg is not None else None
    return {
        "publication_id": int(publication.id),
        "universidade": (uni.name if uni and uni.name else "N/A"),
        "sigla_uni": (uni.acronym if uni and uni.acronym else "N/A"),
        "ppg": (ppg.nome_programa if ppg and ppg.nome_programa else "N/A"),
        "sigla_ppg": (ppg.sigla if ppg and ppg.sigla else "N/A"),
        "regiao": (uni.region if uni and uni.region else "N/A"),
        "nota_capes": str(ppg.nota_capes) if ppg and ppg.nota_capes else "N/A",
        "ano": int(publication.ano) if getattr(publication, "ano", None) else 0,
        "tipo_documento": getattr(publication, "tipo_documento", None) or "N/A",
        "model": model_name or os.getenv("OPENAI_MODEL", "text-embedding-3-large"),
    }


def upsert_vectors(
    engine: str,
    dataset: str,
    vectors: Dict[int, List[float]],
    documents: Optional[Dict[int, str]] = None,
    metadatas: Optional[Dict[int, Dict]] = None,
    model_name: Optional[str] = None,
) -> int:
    """Insere/atualiza vetores no Chroma em batches. Retorna nº de upserts."""
    if not vectors:
        return 0
    if not is_available():
        raise RuntimeError("Chroma indisponível (CHROMA_ENABLED=false ou sem chromadb).")
    engine, dataset = settings.normalize(engine, dataset)
    col = get_collection(engine, dataset, create=True)
    _name, expected_dim = settings.COLLECTIONS[(engine, dataset)]

    ids, embs, docs, metas = [], [], [], []
    for pub_id, vec in vectors.items():
        vec = [float(x) for x in vec]
        if len(vec) != expected_dim:
            raise ValueError(
                f"dimensão inesperada p/ {(engine, dataset)}: "
                f"pub {pub_id} tem {len(vec)}, esperado {expected_dim}"
            )
        ids.append(chroma_id(pub_id))
        embs.append(vec)
        docs.append((documents or {}).get(pub_id))
        meta = dict((metadatas or {}).get(pub_id) or {})
        meta.setdefault("publication_id", int(pub_id))
        if model_name:
            meta.setdefault("model", model_name)
        metas.append(meta)

    done = 0
    for i in range(0, len(ids), settings.UPSERT_BATCH_SIZE):
        sl = slice(i, i + settings.UPSERT_BATCH_SIZE)
        kwargs = {"ids": ids[sl], "embeddings": embs[sl], "metadatas": metas[sl]}
        if any(d is not None for d in docs[sl]):
            kwargs["documents"] = [d if d is not None else "" for d in docs[sl]]
        col.upsert(**kwargs)
        done += len(ids[sl])
    return done


def fetch_vectors(
    engine: str, dataset: str, publication_ids: Iterable[int], as_array: bool = False
) -> Dict[int, List[float]]:
    """Busca vetores por ids no Chroma. Sem fallback (usar resolve_vectors).

    as_array=True devolve np.ndarray float32 por id (sem criar ~N*D floats Python);
    default mantém list[float] para os demais consumidores.
    """
    publication_ids = [int(i) for i in publication_ids]
    if not publication_ids or not is_available():
        return {}
    engine, dataset = settings.normalize(engine, dataset)
    col = get_collection(engine, dataset, create=False)
    if col is None or col.count() == 0:
        return {}
    out: Dict[int, List[float]] = {}
    for i in range(0, len(publication_ids), settings.FETCH_BATCH_SIZE):
        batch = publication_ids[i : i + settings.FETCH_BATCH_SIZE]
        res = col.get(ids=[chroma_id(p) for p in batch], include=["embeddings"])
        embs = res.get("embeddings")
        if embs is None:
            continue
        for cid, emb in zip(res.get("ids", []), embs):
            pid = publication_id_from_chroma_id(cid)
            if pid is not None and emb is not None:
                out[pid] = (
                    np.asarray(emb, dtype=np.float32)
                    if as_array
                    else [float(x) for x in emb]
                )
    return out


def fetch_all(engine: str, dataset: str) -> Dict[int, List[float]]:
    """Todos os vetores da coleção (paginado). Sem fallback."""
    if not is_available():
        return {}
    engine, dataset = settings.normalize(engine, dataset)
    col = get_collection(engine, dataset, create=False)
    if col is None:
        return {}
    total = col.count()
    out: Dict[int, List[float]] = {}
    offset = 0
    while offset < total:
        res = col.get(
            limit=settings.FETCH_BATCH_SIZE,
            offset=offset,
            include=["embeddings"],
        )
        ids = res.get("ids", [])
        if not ids:
            break
        embs = res.get("embeddings")
        if embs is None:
            break
        for cid, emb in zip(ids, embs):
            pid = publication_id_from_chroma_id(cid)
            if pid is not None and emb is not None:
                out[pid] = [float(x) for x in emb]
        offset += len(ids)
    return out


def existing_ids(engine: str, dataset: str) -> set[int]:
    """Ids com vetor no Chroma (p/ detecção de pendências). Sem fallback."""
    if not is_available():
        return set()
    engine, dataset = settings.normalize(engine, dataset)
    col = get_collection(engine, dataset, create=False)
    if col is None:
        return set()
    total = col.count()
    found: set[int] = set()
    offset = 0
    while offset < total:
        res = col.get(limit=settings.FETCH_BATCH_SIZE, offset=offset, include=[])
        ids = res.get("ids", [])
        if not ids:
            break
        for cid in ids:
            pid = publication_id_from_chroma_id(cid)
            if pid is not None:
                found.add(pid)
        offset += len(ids)
    return found


def query_similar(
    engine: str,
    dataset: str,
    query_vector: List[float],
    n_results: int = 50,
    where: Optional[Dict] = None,
    min_similarity: Optional[float] = None,
) -> List[Dict]:
    """Busca por similaridade no Chroma (hnsw:space=cosine → similaridade = 1 - distância).

    Retorna [{"publication_id": int, "similarity": float, "distance": float}]
    ordenado por similaridade desc. Sem fallback SQLite.
    """
    if not is_available():
        return []
    engine, dataset = settings.normalize(engine, dataset)
    col = get_collection(engine, dataset, create=False)
    if col is None or col.count() == 0:
        return []
    total = col.count()
    res = col.query(
        query_embeddings=[[float(x) for x in query_vector]],
        n_results=min(int(n_results), total),
        where=where,
        include=["distances"],
    )
    out = []
    for cid, dist in zip(res.get("ids", [[]])[0], res.get("distances", [[]])[0]):
        pid = publication_id_from_chroma_id(cid)
        if pid is None:
            continue
        sim = max(-1.0, min(1.0, 1.0 - float(dist)))
        if min_similarity is not None and sim < min_similarity:
            continue
        out.append(
            {"publication_id": pid, "similarity": sim, "distance": float(dist)}
        )
    return out


def _sqlite_fallback(
    db, engine: str, dataset: str, publication_ids: Optional[set[int]]
) -> Dict[int, List[float]]:
    """Lê vetores das colunas legadas (quando ainda existem)."""
    model_cls = model_cls_for(dataset)
    col_name = sqlite_column_for(engine, dataset)
    if not hasattr(model_cls, col_name):
        return {}
    column = getattr(model_cls, col_name)
    q = db.query(model_cls.publication_id, column)
    if publication_ids is not None:
        publication_ids = set(int(i) for i in publication_ids)
        if not publication_ids:
            return {}
        q = q.filter(model_cls.publication_id.in_(publication_ids))
    q = q.filter(column.isnot(None), column != "")
    out: Dict[int, List[float]] = {}
    for pub_id, raw in q.all():
        try:
            out[int(pub_id)] = [float(x) for x in json.loads(raw)]
        except (ValueError, TypeError):
            continue
    return out


def resolve_vectors(
    db,
    dataset: str = "completo",
    engine: str = "ai",
    publication_ids: Optional[Iterable[int]] = None,
    as_array: bool = False,
) -> Dict[int, List[float]]:
    """Dual-read em batch: Chroma primeiro, SQLite legado p/ ids faltantes.

    publication_ids=None → todos os vetores (união Chroma + SQLite).
    as_array=True → valores como np.ndarray float32 (pipeline de topologia).
    """
    engine, dataset = settings.normalize(engine, dataset)
    wanted = set(int(i) for i in publication_ids) if publication_ids is not None else None

    chroma_vecs: Dict[int, List[float]] = {}
    if is_available():
        if wanted is not None:
            chroma_vecs = fetch_vectors(engine, dataset, wanted, as_array=as_array)
        else:
            chroma_vecs = fetch_all(engine, dataset)

    if wanted is not None:
        missing = wanted - set(chroma_vecs)
        if missing:
            chroma_vecs.update(_sqlite_fallback(db, engine, dataset, missing))
    else:
        legacy = _sqlite_fallback(db, engine, dataset, None)
        for pid, vec in legacy.items():
            chroma_vecs.setdefault(pid, vec)
    if as_array:
        for pid, vec in chroma_vecs.items():
            if not isinstance(vec, np.ndarray):
                chroma_vecs[pid] = np.asarray(vec, dtype=np.float32)
    return chroma_vecs


def save_embedding(
    engine: str,
    dataset: str,
    publication_id: int,
    vector: List[float],
    document: Optional[str] = None,
    metadata: Optional[Dict] = None,
    db_record=None,
    model_name: Optional[str] = None,
) -> bool:
    """Escrita dupla: coluna SQLite legada (se existir no model) + Chroma.

    Retorna True se escreveu no Chroma.
    """
    engine, dataset = settings.normalize(engine, dataset)
    if db_record is not None:
        col_name = sqlite_column_for(engine, dataset)
        if hasattr(db_record, col_name):
            try:
                setattr(db_record, col_name, json.dumps([float(x) for x in vector]))
            except (ValueError, TypeError):
                pass
    if not is_available():
        return False
    docs = {int(publication_id): document} if document is not None else None
    metas = {int(publication_id): metadata} if metadata is not None else None
    upsert_vectors(
        engine, dataset, {int(publication_id): vector},
        documents=docs, metadatas=metas, model_name=model_name,
    )
    return True
