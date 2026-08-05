"""
Audita e remove referências citadas duplicadas dentro da mesma publicação.

Uso:
    python -m backend.scripts.cleanup_duplicate_cited_references
    python -m backend.scripts.cleanup_duplicate_cited_references --apply

Sem --apply o script apenas grava o relatório. A remoção automática é limitada
a cópias com raw_text equivalente (Unicode, espaços e caixa normalizados), mesmos
autores e sem vínculos com outra publicação.
Casos com apenas título e ano equivalentes permanecem no relatório para curadoria.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.database import connection, models
from backend.utils.reference_identity import normalize_raw_text
from backend.utils.citation_parser import normalize_title


def _author_signature(db: Session, reference_id: int) -> list[dict]:
    rows = db.execute(
        select(
            models.cited_reference_authors.c.canonical_author_id,
            models.cited_reference_authors.c.ordem,
            models.cited_reference_authors.c.validation_need,
        )
        .where(models.cited_reference_authors.c.cited_reference_id == reference_id)
        .order_by(models.cited_reference_authors.c.ordem)
    ).all()
    return [
        {
            "canonical_author_id": row.canonical_author_id,
            "ordem": row.ordem,
            "validation_need": row.validation_need,
        }
        for row in rows
    ]


def _publication_ids_for_reference(db: Session, reference_id: int) -> list[int]:
    return list(
        db.execute(
            select(models.publication_cited_references.c.publication_id)
            .where(models.publication_cited_references.c.cited_reference_id == reference_id)
            .order_by(models.publication_cited_references.c.publication_id)
        ).scalars()
    )


def build_duplicate_report(db: Session) -> dict:
    """Retorna candidatos automáticos e candidatos para revisão manual."""
    rows = db.execute(
        select(
            models.publication_cited_references.c.publication_id,
            models.CitedReference,
        )
        .join(
            models.CitedReference,
            models.CitedReference.id
            == models.publication_cited_references.c.cited_reference_id,
        )
        .where(
            models.CitedReference.raw_text.isnot(None),
            models.CitedReference.raw_text != "",
        )
        .order_by(
            models.publication_cited_references.c.publication_id,
            models.CitedReference.id,
        )
    ).all()

    by_raw_text: dict[tuple[int, str], list[models.CitedReference]] = defaultdict(list)
    global_by_raw_text: dict[str, dict[int, models.CitedReference]] = defaultdict(dict)
    by_title_year: dict[tuple[int, str, int], list[models.CitedReference]] = defaultdict(list)

    for publication_id, reference in rows:
        raw_text = normalize_raw_text(reference.raw_text)
        by_raw_text[(publication_id, raw_text)].append(reference)
        global_by_raw_text[raw_text][reference.id] = reference

        if reference.parsed_title and reference.parsed_year:
            by_title_year[
                (publication_id, normalize_title(reference.parsed_title), reference.parsed_year)
            ].append(reference)

    automatic = []
    automatic_reference_ids = set()
    for (publication_id, raw_text), references in by_raw_text.items():
        if len(references) < 2:
            continue

        references = sorted(references, key=lambda reference: reference.id)
        author_signatures = [_author_signature(db, reference.id) for reference in references]
        only_this_publication = all(
            _publication_ids_for_reference(db, reference.id) == [publication_id]
            for reference in references
        )
        same_authors = all(signature == author_signatures[0] for signature in author_signatures[1:])

        group = {
            "publication_id": publication_id,
            "raw_text": raw_text,
            "keep_reference_id": references[0].id,
            "duplicate_reference_ids": [reference.id for reference in references[1:]],
            "reference_ids": [reference.id for reference in references],
            "author_signature": author_signatures[0],
            "safe_to_remove": only_this_publication and same_authors,
            "reason": (
                "Mesmo texto bruto, mesmos autores e sem compartilhamento entre publicações."
                if only_this_publication and same_authors
                else "Requer revisão: autores divergentes ou referência compartilhada."
            ),
        }
        if group["safe_to_remove"]:
            automatic.append(group)
            automatic_reference_ids.update(group["reference_ids"])

    review = []
    for (publication_id, normalized_title, year), references in by_title_year.items():
        if len(references) < 2:
            continue

        reference_ids = sorted(reference.id for reference in references)
        if set(reference_ids).issubset(automatic_reference_ids):
            continue

        review.append(
            {
                "publication_id": publication_id,
                "normalized_title": normalized_title,
                "year": year,
                "reference_ids": reference_ids,
                "raw_texts": [reference.raw_text for reference in references],
                "reason": "Mesmo título normalizado e ano; não removido automaticamente.",
            }
        )

    global_raw_text_groups = []
    for normalized_raw_text, references_by_id in global_by_raw_text.items():
        references = sorted(references_by_id.values(), key=lambda reference: reference.id)
        if len(references) < 2:
            continue
        global_raw_text_groups.append(
            {
                "normalized_raw_text": normalized_raw_text,
                "reference_ids": [reference.id for reference in references],
                "publication_ids_by_reference": {
                    str(reference.id): _publication_ids_for_reference(db, reference.id)
                    for reference in references
                },
                "reason": (
                    "Mesmo raw_text normalizado em registros distintos; não mesclado "
                    "automaticamente porque pode haver autores ou metadados divergentes."
                ),
            }
        )

    return {
        "automatic_groups": automatic,
        "review_groups": review,
        "global_raw_text_groups": global_raw_text_groups,
        "summary": {
            "automatic_groups": len(automatic),
            "automatic_reference_rows_to_remove": sum(
                len(group["duplicate_reference_ids"]) for group in automatic
            ),
            "review_groups": len(review),
            "global_raw_text_groups": len(global_raw_text_groups),
        },
    }


def apply_automatic_cleanup(db: Session, report: dict) -> int:
    """Remove somente as cópias validadas no relatório atual."""
    deleted_references = 0
    try:
        for group in report["automatic_groups"]:
            for reference_id in group["duplicate_reference_ids"]:
                db.execute(
                    delete(models.publication_cited_references).where(
                        models.publication_cited_references.c.cited_reference_id == reference_id
                    )
                )
                db.execute(
                    delete(models.cited_reference_authors).where(
                        models.cited_reference_authors.c.cited_reference_id == reference_id
                    )
                )
                db.execute(
                    delete(models.CitedReference).where(models.CitedReference.id == reference_id)
                )
                deleted_references += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return deleted_references


def main():
    parser = argparse.ArgumentParser(description="Audita duplicatas de citações.")
    parser.add_argument("--apply", action="store_true", help="Aplica a limpeza automática.")
    parser.add_argument(
        "--report",
        default="reports/cited_reference_duplicate_audit.json",
        help="Caminho do relatório JSON.",
    )
    args = parser.parse_args()

    db = connection.SessionLocal()
    try:
        report = build_duplicate_report(db)
        if args.apply:
            report["deleted_reference_rows"] = apply_automatic_cleanup(db, report)
        else:
            report["deleted_reference_rows"] = 0

        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report["summary"], ensure_ascii=False))
        print(f"Relatório salvo em: {report_path}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
