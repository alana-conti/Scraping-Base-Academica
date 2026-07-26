"""
Migração: Suporte multi-autor para referências citadas.

Uso:
    python -m backend.scripts.migrate_multi_author

Esta migração:
1. Cria a tabela cited_reference_authors (com validation_need)
2. Migra dados existentes (canonical_author_id → tabela associativa)
3. Remove validation_status de CitedReference
4. Remove validation_need de CanonicalAuthor
5. Remove a coluna canonical_author_id (APÓS validação)
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session
from backend.database.models import (
    Base,
    CitedReference,
    CanonicalAuthor,
    cited_reference_authors,
)


DATABASE_URL = "sqlite:///./academic_data.db"


def migrate():
    engine = create_engine(DATABASE_URL)
    inspector = inspect(engine)

    existing_tables = inspector.get_table_names()

    # 1. Criar tabela cited_reference_authors se não existir
    if "cited_reference_authors" not in existing_tables:
        print("Criando tabela cited_reference_authors...")
        cited_reference_authors.create(engine)
        print("Tabela criada com sucesso.")
    else:
        print("Tabela cited_reference_authors já existe.")
        # Verificar se a coluna validation_need existe
        columns = [col["name"] for col in inspector.get_columns("cited_reference_authors")]
        if "validation_need" not in columns:
            print("Adicionando coluna validation_need...")
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE cited_reference_authors ADD COLUMN validation_need INTEGER NOT NULL DEFAULT 0"))
                conn.commit()
            print("Coluna adicionada com sucesso.")

    # 2. Migrar dados existentes
    with Session(engine) as db:
        # Verificar se a coluna canonical_author_id ainda existe
        columns = [col["name"] for col in inspector.get_columns("cited_references")]
        has_old_column = "canonical_author_id" in columns

        if has_old_column:
            print("Migrando dados de canonical_author_id para tabela associativa...")

            # Buscar todas as referências com autor
            refs_with_author = (
                db.query(CitedReference)
                .filter(CitedReference.canonical_author_id.isnot(None))
                .all()
            )

            migrated_count = 0
            for ref in refs_with_author:
                # Verificar se já existe na tabela associativa
                exists = db.execute(
                    cited_reference_authors.select().where(
                        (cited_reference_authors.c.cited_reference_id == ref.id)
                        & (
                            cited_reference_authors.c.canonical_author_id
                            == ref.canonical_author_id
                        )
                    )
                ).first()

                if not exists:
                    db.execute(
                        cited_reference_authors.insert().values(
                            cited_reference_id=ref.id,
                            canonical_author_id=ref.canonical_author_id,
                            ordem=1,
                            validation_need=0,  # Dados existentes são considerados aprovados
                        )
                    )
                    migrated_count += 1

            db.commit()
            print(f"Registros migrados: {migrated_count}")

        else:
            print("Coluna canonical_author_id não encontrada (já removida ou tabela nova).")

    # 3. Verificar e remover validation_status de CitedReference
    with Session(engine) as db:
        columns = [col["name"] for col in inspector.get_columns("cited_references")]
        if "validation_status" in columns:
            print("ATENÇÃO: Coluna validation_status encontrada em CitedReferences.")
            print("SQLite não suporta DROP COLUMN diretamente.")
            print("A coluna será mantida até recriação manual da tabela.")
            print("Para remover a coluna, execute:")
            print("  1. Faça backup do banco")
            print("  2. Recrie a tabela cited_references sem a coluna validation_status")
            print("  3. Copie os dados de volta")
        else:
            print("Coluna validation_status não encontrada (já removida).")

    # 4. Verificar e remover validation_need de CanonicalAuthor
    with Session(engine) as db:
        columns = [col["name"] for col in inspector.get_columns("canonical_authors")]
        if "validation_need" in columns:
            print("ATENÇÃO: Coluna validation_need encontrada em CanonicalAuthors.")
            print("SQLite não suporta DROP COLUMN diretamente.")
            print("A coluna será mantida até recriação manual da tabela.")
            print("Para remover a coluna, execute:")
            print("  1. Faça backup do banco")
            print("  2. Recrie a tabela canonical_authors sem a coluna validation_need")
            print("  3. Copie os dados de volta")
        else:
            print("Coluna validation_need não encontrada (já removida).")

    # 5. Verificar integridade
    with Session(engine) as db:
        total_refs = db.query(CitedReference).count()
        total_links = db.execute(
            text("SELECT COUNT(*) FROM cited_reference_authors")
        ).scalar()
        total_authors = db.query(CanonicalAuthor).count()

        print(f"\nVerificação de integridade:")
        print(f"  Total de CitedReferences: {total_refs}")
        print(f"  Total de vínculos autor-ref: {total_links}")
        print(f"  Total de CanonicalAuthors: {total_authors}")

        # Verificar referências sem autor
        refs_without_author = (
            db.query(CitedReference)
            .outerjoin(
                cited_reference_authors,
                CitedReference.id == cited_reference_authors.c.cited_reference_id,
            )
            .filter(cited_reference_authors.c.cited_reference_id.is_(None))
            .count()
        )
        print(f"  Referências sem autor: {refs_without_author}")

        # Verificar distribuição de validation_need
        pending_count = db.execute(
            text("SELECT COUNT(*) FROM cited_reference_authors WHERE validation_need = 1")
        ).scalar()
        approved_count = db.execute(
            text("SELECT COUNT(*) FROM cited_reference_authors WHERE validation_need = 0")
        ).scalar()
        print(f"  Vínculos pendentes (validation_need=1): {pending_count}")
        print(f"  Vínculos aprovados (validation_need=0): {approved_count}")

    print("\nMigração concluída com sucesso!")


if __name__ == "__main__":
    migrate()
