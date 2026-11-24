"""usage_events: eventos de uso com sessão anônima

Registra interações de quem usa o sistema com ou sem login (aba de análise aberta,
busca, PDF aberto, exportação...). session_id é aleatório por aba, sem cookie.

Guard via inspector: no-op em bancos onde create_all já criou a tabela.

Revision ID: b7d4e1a9c2f3
Revises: a3f1c7d2e9b4
Create Date: 2026-11-24 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b7d4e1a9c2f3'
down_revision: Union[str, None] = 'a3f1c7d2e9b4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TABLE = "usage_events"
_INDEXES = ("event", "session_id", "timestamp")


def _has_table() -> bool:
    return _TABLE in sa.inspect(op.get_bind()).get_table_names()


def upgrade() -> None:
    if _has_table():
        return
    op.create_table(
        _TABLE,
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event", sa.String(length=40), nullable=False),
        sa.Column("session_id", sa.String(length=64), nullable=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("props", sa.Text(), nullable=True),
        sa.Column("timestamp", sa.DateTime(), nullable=True),
    )
    for col in _INDEXES:
        op.create_index(f"ix_{_TABLE}_{col}", _TABLE, [col])


def downgrade() -> None:
    if not _has_table():
        return
    for col in _INDEXES:
        op.drop_index(f"ix_{_TABLE}_{col}", table_name=_TABLE)
    op.drop_table(_TABLE)
