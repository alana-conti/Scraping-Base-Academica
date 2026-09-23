"""Backfill offline do cache topológico persistido (primeiro preenchimento).

Roda o pipeline topológico uma vez por combo e grava run + métricas por pub
em topology_analysis_runs / publication_topology_cache. Após o backfill,
GET /publications?include_ipg=true vira lookup por PK (ms) em vez de
pipeline full-dataset por request.

Uso (da raiz do projeto, com .venv ativo):
    python backend/scripts/build_topology_cache.py
    python backend/scripts/build_topology_cache.py --combo tfidf/completo --force
    python backend/scripts/build_topology_cache.py --combo ai/completo --combo tfidf/completo --keep-runs 5

Re-rodar após coletar embeddings novos (ou via hook em collect_ai_batch_results.py).
"""
import argparse
import os
import sys

# Add the project root to sys.path to allow imports from backend
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.database import connection
from backend.topology.cache_builder import DEFAULT_COMBOS, build_runs


def parse_args():
    parser = argparse.ArgumentParser(description="Backfill do cache topológico persistido.")
    parser.add_argument(
        "--combo",
        action="append",
        default=None,
        metavar="ENGINE/DATASET",
        help="Combo(s) a processar (ex.: ai/completo). Pode repetir. Padrão: ai/completo + tfidf/completo.",
    )
    parser.add_argument("--k", type=int, default=10, help="k de vizinhos (padrão: 10, igual ao request path).")
    parser.add_argument("--threshold-method", default="mean", choices=["mean", "median"])
    parser.add_argument("--force", action="store_true", help="Recomputa mesmo se já existir run para a tupla.")
    parser.add_argument("--keep-runs", type=int, default=3, help="Runs recentes mantidos por tupla (padrão: 3).")
    return parser.parse_args()


def main():
    args = parse_args()
    combos = DEFAULT_COMBOS
    if args.combo:
        combos = []
        for raw in args.combo:
            try:
                engine, dataset = raw.split("/", 1)
            except ValueError:
                print(f"Combo inválido: {raw!r} (use ENGINE/DATASET, ex.: ai/completo)")
                sys.exit(2)
            combos.append((engine.strip(), dataset.strip()))

    connection.init_db()
    db = connection.SessionLocal()
    try:
        print(f"=== Backfill topológico: {len(combos)} combo(s), k={args.k}, method={args.threshold_method} ===")
        for result in build_runs(
            db,
            combos=combos,
            k=args.k,
            threshold_method=args.threshold_method,
            force=args.force,
            keep_runs=args.keep_runs,
        ):
            print(result)
    finally:
        db.close()


if __name__ == "__main__":
    main()
