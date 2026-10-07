"""unique global alias_name (Etapa 1 — aliases determinísticos)

Troca a unicidade de author_aliases de (canonical_author_id, alias_name)
para alias_name global (uq_author_alias_alias_name). A resolução
(resolve_author_entity) aceita um alias somente com exatamente um alvo;
com unicidade global o banco passa a garantir o que hoje é só invariante
de código.

Fail-fast (decisão registrada): se o mesmo alias normalizado
(UPPER(TRIM())) apontar para >1 autor canônico, a migração aborta com a
lista — a curadoria resolve via UI antes. Nenhuma linha é mesclada ou
apagada aqui. Caso conhecido: 'FLORIT, LUCIANO' → 884 ('FLORIT, LUCIANO
FELIX') + 4075 ('FLORIT, LUCIANO FÉLIX'), provavelmente a mesma pessoa
com/sem acento.

Backfill idempotente: normaliza alias_name para UPPER(TRIM()) — mesma
normalização da resolução (strip().upper()); hoje 52/52 já estão
normalizados, cobre legados em mixed case.

Guards via inspector: no-op parcial em bancos já neste estado (ex.:
criados via create_all a partir dos models).

Revision ID: 57737e246d1e
Revises: 2537d40b2f59
Create Date: 2026-09-30 12:50:55.003967

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '57737e246d1e'
down_revision: Union[str, None] = '2537d40b2f59'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _unique_covering(table: str, cols: list[str]) -> bool:
    insp = sa.inspect(op.get_bind())
    try:
        uqs = insp.get_unique_constraints(table)
    except Exception:
        return False
    wanted = set(cols)
    return any(set(u.get("column_names") or []) == wanted for u in uqs)


def _normalized_dupes(limit: int = 20) -> list:
    return list(
        op.get_bind().execute(
            sa.text(
                "SELECT UPPER(TRIM(alias_name)) AS norm, "
                "GROUP_CONCAT(canonical_author_id) AS author_ids, "
                "COUNT(DISTINCT canonical_author_id) AS n_authors "
                "FROM author_aliases GROUP BY norm "
                "HAVING n_authors > 1 LIMIT :limit"
            ),
            {"limit": limit},
        )
    )


def _table_exists(table: str) -> bool:
    try:
        return table in sa.inspect(op.get_bind()).get_table_names()
    except Exception:
        return False


def upgrade() -> None:
    if not _table_exists("author_aliases"):
        return
    op.get_bind().execute(
        sa.text(
            "UPDATE author_aliases SET alias_name = UPPER(TRIM(alias_name)) "
            "WHERE alias_name != UPPER(TRIM(alias_name))"
        )
    )

    dupes = _normalized_dupes()
    if dupes:
        detail = "; ".join(
            f"{r[0]} -> autores [{r[1]}]" for r in dupes
        )
        raise RuntimeError(
            "author_aliases possui alias_name em >1 autor canônico "
            f"({detail}) — resolva na curadoria (Mesclar) antes de migrar; "
            "nenhum alias foi mesclado ou apagado"
        )

    has_old = _unique_covering("author_aliases", ["canonical_author_id", "alias_name"])
    has_new = _unique_covering("author_aliases", ["alias_name"])
    if not has_old and has_new:
        return
    with op.batch_alter_table('author_aliases', schema=None) as batch_op:
        if has_old:
            batch_op.drop_constraint(batch_op.f('uq_author_alias_per_author'), type_='unique')
        if not has_new:
            batch_op.create_unique_constraint('uq_author_alias_alias_name', ['alias_name'])


def downgrade() -> None:
    if not _table_exists("author_aliases"):
        return
    has_old = _unique_covering("author_aliases", ["canonical_author_id", "alias_name"])
    has_new = _unique_covering("author_aliases", ["alias_name"])
    if has_old and not has_new:
        return
    with op.batch_alter_table('author_aliases', schema=None) as batch_op:
        if has_new:
            batch_op.drop_constraint('uq_author_alias_alias_name', type_='unique')
        if not has_old:
            batch_op.create_unique_constraint(batch_op.f('uq_author_alias_per_author'), ['canonical_author_id', 'alias_name'])
