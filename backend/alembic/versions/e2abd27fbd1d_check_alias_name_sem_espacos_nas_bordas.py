"""check alias_name sem espacos nas bordas (Etapa 1 — aliases deterministicos)

Backstop no banco para a normalizacao feita em Python (@validates em
AuthorAlias: strip().upper()). O UPPER() do SQLite so dobra ASCII, por isso
o case e os acentos sao normalizados na escrita via ORM e o CHECK cobre
apenas espacos nas bordas — que o TRIM() do SQLite trata bem, inclusive
para SQL cru fora do ORM.

Fail-fast: se houver alias fora do padrao, a migracao aborta listando os
ofensores em vez de normalizar silenciosamente (nenhuma linha e alterada
aqui). Hoje 51/51 ja estao normalizados.

Guards via inspector: no-op em bancos ja neste estado (ex.: criados via
create_all a partir dos models).

Revision ID: e2abd27fbd1d
Revises: 57737e246d1e
Create Date: 2026-10-07 03:02:30.683293

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e2abd27fbd1d'
down_revision: Union[str, None] = '57737e246d1e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CK_NAME = 'ck_author_alias_no_edge_space'


def _table_exists(table: str) -> bool:
    try:
        return table in sa.inspect(op.get_bind()).get_table_names()
    except Exception:
        return False


def _check_names(table: str) -> set:
    try:
        return {c.get("name") for c in sa.inspect(op.get_bind()).get_check_constraints(table)}
    except Exception:
        return set()


def _offenders(limit: int = 20) -> list:
    return list(
        op.get_bind().execute(
            sa.text(
                "SELECT id, canonical_author_id, alias_name FROM author_aliases "
                "WHERE alias_name != TRIM(alias_name) LIMIT :limit"
            ),
            {"limit": limit},
        )
    )


def upgrade() -> None:
    if not _table_exists("author_aliases"):
        return
    bad = _offenders()
    if bad:
        detail = "; ".join(f"id={r[0]} autor={r[1]} {r[2]!r}" for r in bad)
        raise RuntimeError(
            "author_aliases possui alias_name com espacos nas bordas "
            f"({detail}) — normalize via curadoria/ORM antes de migrar; "
            "nenhum alias foi alterado"
        )
    if CK_NAME in _check_names("author_aliases"):
        return
    with op.batch_alter_table('author_aliases', schema=None) as batch_op:
        batch_op.create_check_constraint(CK_NAME, sa.text("alias_name = TRIM(alias_name)"))


def downgrade() -> None:
    if not _table_exists("author_aliases"):
        return
    if CK_NAME not in _check_names("author_aliases"):
        return
    with op.batch_alter_table('author_aliases', schema=None) as batch_op:
        batch_op.drop_constraint(CK_NAME, type_='check')
