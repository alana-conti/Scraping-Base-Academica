"""
Relatório piloto OpenAlex 2.x — amostra ≥30 âncoras

Uso:
  OPENALEX_API_KEY=sua_chave .venv/bin/python -m backend.scripts.evaluate_openalex_pilot --limit 30 --use-cache
  # sem --use-cache força re-busca (ignora TTL)

Saída: tabela no stdout + JSON opcional --json-out pilot.json
Requer OPENALEX_API_KEY (Bearer) — https://help.openalex.org/api/authentication/
"""

import argparse
import json
import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from sqlalchemy import select
from backend.database import connection, models
from backend.utils import openalex_service


def parse_args():
    p = argparse.ArgumentParser(description="Avalia piloto OpenAlex 2.0/2.1")
    p.add_argument("--limit", type=int, default=30, help="Qtd âncoras (default 30)")
    p.add_argument("--use-cache", action="store_true", help="Usa cache TTL 30d (default: re-busca)")
    p.add_argument("--json-out", type=str, default=None, help="Caminho para salvar JSON")
    return p.parse_args()


def main():
    args = parse_args()
    db = connection.SessionLocal()
    try:
        # âncoras: refs pendentes com titulo>=10 e year not null
        pend_ids = [
            r[0]
            for r in db.query(models.cited_reference_authors.c.cited_reference_id)
            .filter(models.cited_reference_authors.c.validation_need == 1)
            .distinct()
            .all()
        ]
        anchors = []
        for rid in pend_ids:
            ref = db.query(models.CitedReference).filter(models.CitedReference.id == rid).first()
            if ref and ref.parsed_title and len(ref.parsed_title.strip()) >= 10 and ref.parsed_year is not None:
                anchors.append(ref)
            if len(anchors) >= args.limit:
                break

        if not anchors:
            print("Nenhuma âncora elegível (titulo>=10 + year).")
            return

        use_cache = bool(args.use_cache)
        rows = []
        high_count = 0
        expansion_total = 0
        for ref in anchors:
            ev = openalex_service.evidence_for_reference(db, ref.id, use_cache=use_cache)
            conf = ev.get("confidence", "NO_MATCH")
            is_high = conf == "HIGH" and ev.get("mapped_author")
            if is_high:
                high_count += 1
            exp = None
            sugg_n = 0
            if is_high:
                try:
                    exp = openalex_service.expansion_for_anchor(db, ref.id, use_cache=use_cache)
                    sugg_n = len(exp.get("suggestions") or [])
                    expansion_total += sugg_n
                except Exception as e:
                    exp = {"error": str(e)}
            rows.append(
                {
                    "reference_id": ref.id,
                    "parsed_title": ref.parsed_title[:60],
                    "parsed_year": ref.parsed_year,
                    "confidence": conf,
                    "is_high": bool(is_high),
                    "openalex_id": (ev.get("work") or {}).get("openalex_id"),
                    "mapped_author": (ev.get("mapped_author") or {}).get("display_name"),
                    "openalex_author_id": (ev.get("mapped_author") or {}).get("openalex_author_id"),
                    "cache_hit": ev.get("cache_hit", False),
                    "expansion_suggestions": sugg_n,
                }
            )

        total = len(rows)
        print(f"\nÂncoras avaliadas: {total} (HIGH={high_count}, {high_count/total*100:.1f}%)")
        print(f"Expansão total (sugestões agrupadas): {expansion_total}")
        print(f"Cache: {'TTL 30d' if use_cache else 're-busca (sem cache)'}")
        print("-" * 100)
        for r in rows:
            flag = "HIGH" if r["is_high"] else r["confidence"]
            print(
                f"#{r['reference_id']:4} {flag:8} {str(r['parsed_year']):4} {r['parsed_title']:60} -> {r['mapped_author'] or '-':20} {r['openalex_id'] or '':30} exp:+{r['expansion_suggestions']} {'(cache)' if r['cache_hit'] else ''}"
            )
        if args.json_out:
            with open(args.json_out, "w", encoding="utf-8") as f:
                json.dump({"total": total, "high": high_count, "expansion_total": expansion_total, "rows": rows}, f, ensure_ascii=False, indent=2)
            print(f"\nJSON salvo em {args.json_out}")
        print("\nCritério 2.x: medir precisão manual em amostra HIGH antes de liberar Etapa 3 (auto).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
