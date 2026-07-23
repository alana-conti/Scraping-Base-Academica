"""
Migração: Criar tabela associativa publication_cited_references e deduplicar CitedReferences.

Uso:
    python -m backend.scripts.migrate_cited_references
"""

import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session
from backend.database.models import Base, CitedReference, Publication, publication_cited_references


DATABASE_URL = "sqlite:///./academic_data.db"


def normalize_title(title: str) -> str:
    if not title:
        return ""
    t = title.lower().strip()
    t = re.sub(r"[^\w\s]", "", t)
    t = re.sub(r"\s+", " ", t)
    return t


def migrate():
    engine = create_engine(DATABASE_URL)
    inspector = inspect(engine)

    existing_tables = inspector.get_table_names()
    if "publication_cited_references" not in existing_tables:
        print("Criando tabela publication_cited_references...")
        publication_cited_references.create(engine)
        print("Tabela criada com sucesso.")
    else:
        print("Tabela publication_cited_references já existe.")

    with Session(engine) as db:
        refs = db.query(CitedReference).all()
        print(f"Total de CitedReferences: {len(refs)}")

        linked_count = 0
        for ref in refs:
            if ref.publication_id:
                exists = db.execute(
                    publication_cited_references.select().where(
                        (publication_cited_references.c.publication_id == ref.publication_id)
                        & (publication_cited_references.c.cited_reference_id == ref.id)
                    )
                ).first()
                if not exists:
                    db.execute(
                        publication_cited_references.insert().values(
                            publication_id=ref.publication_id,
                            cited_reference_id=ref.id,
                        )
                    )
                    linked_count += 1
        print(f"Vínculos criados na tabela associativa: {linked_count}")

        print("Deduplicando CitedReferences...")
        all_refs = (
            db.query(CitedReference)
            .filter(CitedReference.canonical_author_id.isnot(None))
            .all()
        )

        groups = {}
        for ref in all_refs:
            key = (
                ref.canonical_author_id,
                normalize_title(ref.parsed_title),
                ref.parsed_year,
            )
            if key not in groups:
                groups[key] = []
            groups[key].append(ref)

        removed_count = 0
        for key, group in groups.items():
            if len(group) <= 1:
                continue
            group.sort(key=lambda r: r.id)
            keep = group[0]
            duplicates = group[1:]

            for dup in duplicates:
                pubs = db.execute(
                    publication_cited_references.select().where(
                        publication_cited_references.c.cited_reference_id == dup.id
                    )
                ).fetchall()

                for pub_row in pubs:
                    pub_id = pub_row.publication_id
                    already_linked = db.execute(
                        publication_cited_references.select().where(
                            (publication_cited_references.c.publication_id == pub_id)
                            & (
                                publication_cited_references.c.cited_reference_id
                                == keep.id
                            )
                        )
                    ).first()
                    if not already_linked:
                        db.execute(
                            publication_cited_references.insert().values(
                                publication_id=pub_id,
                                cited_reference_id=keep.id,
                            )
                        )

                db.execute(
                    publication_cited_references.delete().where(
                        publication_cited_references.c.cited_reference_id == dup.id
                    )
                )
                db.delete(dup)
                removed_count += 1

        db.commit()
        print(f"Duplicatas removidas: {removed_count}")

        total_after = db.query(CitedReference).count()
        total_links = db.execute(
            text("SELECT COUNT(*) FROM publication_cited_references")
        ).scalar()
        print(f"CitedReferences restantes: {total_after}")
        print(f"Vínculos na tabela associativa: {total_links}")
        print("Migração concluída com sucesso!")


if __name__ == "__main__":
    migrate()
