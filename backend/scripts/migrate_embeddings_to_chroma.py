"""Migra vetores densos do SQLite (JSON em Text) p/ ChromaDB persistido.

Uso (da raiz do projeto):
    .venv/bin/python backend/scripts/migrate_embeddings_to_chroma.py
    .venv/bin/python backend/scripts/migrate_embeddings_to_chroma.py --validate-only
    .venv/bin/python backend/scripts/migrate_embeddings_to_chroma.py --force --limit 100

O que migra (5 coleções):
    ai/completo      <- publication_embeddings.embeddings_ia
    tfidf/completo   <- publication_embeddings.vetorizacao_tf_idf
    ai/reduzido      <- publication_embeddings_reduzido.embeddings_ia
    tfidf/reduzido   <- publication_embeddings_reduzido.vetorizacao_tf_idf
    tfidf/pares      <- publication_embeddings_reduzido.vetorizacao_tf_idf_2gram

id Chroma = f"pub_{publication_id}"; document = texto_concatenado;
metadata = universidade/ppg/regiao/nota/ano/tipo/model (filtros de busca).

Validação: contagem por coleção + spot-check de cosseno (SQLite vs Chroma)
em até --spot-check amostras por coleção. NÃO altera o SQLite.
"""

import argparse
import json
import os
import sys

import numpy as np

sys.path.append(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

from backend.database import connection, models  # noqa: E402
from backend.vectorstore import settings as vs_settings  # noqa: E402
from backend.vectorstore import store  # noqa: E402
from backend.vectorstore.client import drop_collection  # noqa: E402
from backend.vectorstore.client import count as chroma_count  # noqa: E402

MODEL_CLS = {
    "completo": models.PublicationEmbedding,
    "reduzido": models.PublicationEmbeddingReduzido,
}

MODEL_LABEL = {
    ("ai", "completo"): os.getenv("OPENAI_MODEL", "text-embedding-3-large"),
    ("tfidf", "completo"): "tfidf-lsa-300",
    ("ai", "reduzido"): os.getenv("OPENAI_MODEL", "text-embedding-3-large"),
    ("tfidf", "reduzido"): "tfidf-lsa-300",
    ("tfidf", "pares"): "tfidf-2gram-300",
}

BATCH_ROWS = 500


def _iter_legacy_rows(db, dataset: str, column: str, limit=None):
    """Yields (emb_row, publication) com join p/ metadata, em batches."""
    cls = MODEL_CLS[dataset]
    if not hasattr(cls, column):
        print(f"[skip] coluna {cls.__tablename__}.{column} não existe no schema.")
        return
    col = getattr(cls, column)
    q = (
        db.query(cls)
        .options(
            __import__(
                "sqlalchemy.orm", fromlist=["joinedload"]
            ).joinedload(cls.publication)
            .joinedload(models.Publication.ppg)
            .joinedload(models.PPG.university)
        )
        .filter(col.isnot(None), col != "")
        .order_by(cls.publication_id)
    )
    # NB: limit aplicado em Python (um .limit() posterior sobrescreveria o filtro).
    offset = 0
    yielded = 0
    while True:
        rows = q.offset(offset).limit(BATCH_ROWS).all()
        if not rows:
            break
        for r in rows:
            yield r
            yielded += 1
            if limit is not None and yielded >= limit:
                return
        offset += BATCH_ROWS


def migrate_pair(db, engine: str, dataset: str, limit=None) -> int:
    """Migra uma tupla (engine, dataset). Retorna nº de vetores migrados."""
    engine, dataset = vs_settings.normalize(engine, dataset)
    src_dataset = "reduzido" if dataset in ("reduzido", "pares") else "completo"
    column = vs_settings.SQLITE_COLUMNS[(engine, dataset)]
    label = MODEL_LABEL[(engine, dataset)]
    total = 0
    batch_vec, batch_doc, batch_meta = {}, {}, {}
    n_rows = 0
    for row in _iter_legacy_rows(db, src_dataset, column, limit):
        try:
            vec = [float(x) for x in json.loads(getattr(row, column))]
        except (ValueError, TypeError):
            continue
        pub = row.publication
        if pub is None:
            continue
        pid = int(row.publication_id)
        batch_vec[pid] = vec
        batch_doc[pid] = getattr(row, "texto_concatenado", None)
        batch_meta[pid] = store.build_metadata(pub, model_name=label)
        n_rows += 1
        if len(batch_vec) >= BATCH_ROWS:
            total += store.upsert_vectors(
                engine, dataset, batch_vec,
                documents=batch_doc, metadatas=batch_meta, model_name=label,
            )
            batch_vec, batch_doc, batch_meta = {}, {}, {}
            print(f"  ... {engine}/{dataset}: {total} vetores", flush=True)
    if batch_vec:
        total += store.upsert_vectors(
            engine, dataset, batch_vec,
            documents=batch_doc, metadatas=batch_meta, model_name=label,
        )
    print(f"[ok] {engine}/{dataset}: {total} vetores migrados ({n_rows} linhas lidas).")
    return total


def validate_pair(db, engine: str, dataset: str, spot_check: int = 20) -> bool:
    """Conta + spot-check cosseno SQLite vs Chroma. Retorna True se ok."""
    engine, dataset = vs_settings.normalize(engine, dataset)
    src_dataset = "reduzido" if dataset in ("reduzido", "pares") else "completo"
    column = vs_settings.SQLITE_COLUMNS[(engine, dataset)]
    cls = MODEL_CLS[src_dataset]

    if hasattr(cls, column):
        col = getattr(cls, column)
        n_sqlite = (
            db.query(cls).filter(col.isnot(None), col != "").count()
        )
    else:
        n_sqlite = None  # coluna já removida: só Chroma conta
    n_chroma = chroma_count(engine, dataset)
    print(f"[check] {engine}/{dataset}: sqlite={n_sqlite} chroma={n_chroma}")
    ok = True
    if n_sqlite is not None and n_sqlite != n_chroma:
        print(f"  AVISO: contagens divergem ({n_sqlite} vs {n_chroma}).")
        ok = False

    # Spot-check: compara vetores brutos (cosseno deve ser ~1.0)
    if hasattr(cls, column) and n_chroma and spot_check > 0:
        rows = (
            db.query(cls)
            .filter(col.isnot(None), col != "")
            .order_by(cls.publication_id)
            .limit(min(spot_check * 20, n_sqlite or 0))
            .all()
        )
        checked, worst = 0, 1.0
        for r in rows[:: max(1, len(rows) // spot_check)][:spot_check]:
            pid = int(r.publication_id)
            try:
                a = np.asarray(json.loads(getattr(r, column)), dtype=float)
            except (ValueError, TypeError):
                continue
            got = store.fetch_vectors(engine, dataset, [pid]).get(pid)
            if got is None:
                print(f"  AVISO: pub_{pid} ausente no Chroma.")
                ok = False
                continue
            b = np.asarray(got, dtype=float)
            if a.shape != b.shape:
                print(f"  AVISO: pub_{pid} dims {a.shape} vs {b.shape}.")
                ok = False
                continue
            cos = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))
            worst = min(worst, cos)
            checked += 1
        print(f"  spot-check: {checked} amostras, pior cosseno={worst:.6f}")
        if checked and worst < 0.999:
            print("  AVISO: divergência numérica acima do esperado.")
            ok = False
    return ok


PAIRS = [
    ("ai", "completo"),
    ("tfidf", "completo"),
    ("ai", "reduzido"),
    ("tfidf", "reduzido"),
    ("tfidf", "pares"),
]


def main() -> int:
    ap = argparse.ArgumentParser(description="Migra embeddings SQLite -> ChromaDB.")
    ap.add_argument("--force", action="store_true",
                    help="Apaga e recria as coleções antes de migrar.")
    ap.add_argument("--validate-only", action="store_true",
                    help="Só valida (contagem + spot-check), sem migrar.")
    ap.add_argument("--limit", type=int, default=None,
                    help="Limita linhas por coleção (teste).")
    ap.add_argument("--spot-check", type=int, default=20,
                    help="Amostras por coleção na validação.")
    ap.add_argument("--engines", default="ai,tfidf",
                    help="Subset: ai | tfidf | ai,tfidf")
    ap.add_argument("--datasets", default="completo,reduzido,pares",
                    help="Subset: completo | reduzido | pares (csv)")
    args = ap.parse_args()

    if not store.is_available():
        print("ERRO: Chroma indisponível. Cheque CHROMA_DB_PATH/CHROMA_ENABLED e pip install chromadb.")
        return 2
    print(f"Chroma path: {vs_settings.CHROMA_DB_PATH}")

    wanted_engines = {e.strip() for e in args.engines.split(",")}
    wanted_datasets = {d.strip() for d in args.datasets.split(",")}
    pairs = [(e, d) for e, d in PAIRS if e in wanted_engines and d in wanted_datasets]

    db = connection.SessionLocal()
    try:
        if args.force and not args.validate_only:
            for e, d in pairs:
                name, _ = vs_settings.COLLECTIONS[(e, d)]
                print(f"[force] apagando coleção {name}...")
                drop_collection(e, d)
        if not args.validate_only:
            for e, d in pairs:
                migrate_pair(db, e, d, limit=args.limit)
        print("--- validação ---")
        all_ok = True
        for e, d in pairs:
            if not validate_pair(db, e, d, spot_check=args.spot_check):
                all_ok = False
        print("MIGRAÇÃO OK." if all_ok else "MIGRAÇÃO COM AVISOS (ver acima).")
        return 0 if all_ok else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
