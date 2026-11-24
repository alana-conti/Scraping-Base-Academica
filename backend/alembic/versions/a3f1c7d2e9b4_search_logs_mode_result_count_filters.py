"""search_logs: modo, quantidade de resultados e filtros da busca

Enriquece o log interno de buscas para o painel de Acessos:
- mode: "keyword" | "semantic";
- result_count: total retornado (permite listar buscas sem resultado);
- filters: JSON dos filtros ativos (universidade, ppg, ...).

Todas nullable: linhas antigas ficam com NULL.
Guard via inspector: no-op parcial em bancos já criados via create_all.

Revision ID: a3f1c7d2e9b4
Revises: e2abd27fbd1d
Create Date: 2026-11-23 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a3f1c7d2e9b4'
down_revision: Union[str, None] = 'e2abd27fbd1d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_COLUMNS = {
    "mode": sa.String(),
    "result_count": sa.Integer(),
    "filters": sa.Text(),
}


def _existing() -> set:
    insp = sa.inspect(op.get_bind())
    return {c["name"] for c in insp.get_columns("search_logs")}


def upgrade() -> None:
    missing = [name for name in _COLUMNS if name not in _existing()]
    if missing:
        with op.batch_alter_table("search_logs", schema=None) as batch_op:
            for name in missing:
                batch_op.add_column(sa.Column(name, _COLUMNS[name], nullable=True))


def downgrade() -> None:
    present = [name for name in reversed(list(_COLUMNS)) if name in _existing()]
    if present:
        with op.batch_alter_table("search_logs", schema=None) as batch_op:
            for name in present:
                batch_op.drop_column(name)
