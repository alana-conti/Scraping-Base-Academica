"""topology cache: centroid + thresholds on runs; unique and index on cache

Ativa as tabelas topology_analysis_runs / publication_topology_cache como
cache persistido de IPG (ver backend/topology/cache_builder.py):
- runs ganham global_centroid (JSON) + embedding_count + p20/p80_ipg +
  threshold_method, permitindo fallback de IPG para pubs novas sem
  recomputar o pipeline full-dataset;
- cache ganha UNIQUE(run_id, publication_id) + índice em publication_id,
  para lookup por página em ms.

Guards defensivos via inspector: no-op parcial em bancos já neste estado
(ex.: criados via create_all a partir dos models).

Revision ID: 50dd42ee006e
Revises: 0f6f68c453a5
Create Date: 2026-09-22 21:53:18.202975

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '50dd42ee006e'
down_revision: Union[str, None] = '0f6f68c453a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_RUN_COLUMNS = {
    "threshold_method": sa.String(),
    "global_centroid": sa.Text(),
    "embedding_count": sa.Integer(),
    "p20_ipg": sa.Float(),
    "p80_ipg": sa.Float(),
}


def _run_columns() -> set:
    insp = sa.inspect(op.get_bind())
    return {c["name"] for c in insp.get_columns("topology_analysis_runs")}


def _cache_constraints() -> tuple:
    insp = sa.inspect(op.get_bind())
    uniques = {u["name"] for u in insp.get_unique_constraints("publication_topology_cache")}
    indexes = {i["name"] for i in insp.get_indexes("publication_topology_cache")}
    return uniques, indexes


def upgrade() -> None:
    existing = _run_columns()
    missing = [name for name in _RUN_COLUMNS if name not in existing]
    if missing:
        with op.batch_alter_table("topology_analysis_runs", schema=None) as batch_op:
            for name in missing:
                batch_op.add_column(sa.Column(name, _RUN_COLUMNS[name], nullable=True))

    uniques, indexes = _cache_constraints()
    with op.batch_alter_table("publication_topology_cache", schema=None) as batch_op:
        if "ix_cache_publication_id" not in indexes:
            batch_op.create_index("ix_cache_publication_id", ["publication_id"], unique=False)
        if "uq_cache_run_publication" not in uniques:
            batch_op.create_unique_constraint("uq_cache_run_publication", ["run_id", "publication_id"])


def downgrade() -> None:
    uniques, indexes = _cache_constraints()
    with op.batch_alter_table("publication_topology_cache", schema=None) as batch_op:
        if "uq_cache_run_publication" in uniques:
            batch_op.drop_constraint("uq_cache_run_publication", type_="unique")
        if "ix_cache_publication_id" in indexes:
            batch_op.drop_index("ix_cache_publication_id")

    existing = _run_columns()
    doomed = [name for name in _RUN_COLUMNS if name in existing]
    if doomed:
        with op.batch_alter_table("topology_analysis_runs", schema=None) as batch_op:
            for name in doomed:
                batch_op.drop_column(name)
