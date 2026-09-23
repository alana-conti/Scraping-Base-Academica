"""drop orphan ppgs.status_mapeamento_override; enforce users.email unique

Resolve os 2 drifts conhecidos da baseline 9c2cc1f6d020 (ver `make migrate-diff`):
1. ppgs.status_mapeamento_override: coluna órfã (28/28 NULL, zero referências
   no código) — DROP. Downgrade recria a coluna (dados NÃO recuperáveis).
2. users.email: models declara unique=True, banco não impõe — cria a
   constraint UNIQUE nomeada uq_users_email. Falha com mensagem clara se
   houver emails duplicados (hoje: 3 users, sem duplicatas).

Guards defensivos via inspector: a revision é no-op parcial em bancos já
neste estado (ex.: criados via create_all a partir dos models), então vale
tanto para o .db de desenvolvimento quanto para bancos frescos.

Revision ID: 0f6f68c453a5
Revises: 9c2cc1f6d020
Create Date: 2026-09-18 17:51:47.422838

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0f6f68c453a5'
down_revision: Union[str, None] = '9c2cc1f6d020'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ppgs_has_override() -> bool:
    insp = sa.inspect(op.get_bind())
    return "status_mapeamento_override" in {c["name"] for c in insp.get_columns("ppgs")}


def _users_email_unique() -> bool:
    insp = sa.inspect(op.get_bind())
    return any(
        "email" in (u.get("column_names") or [])
        for u in insp.get_unique_constraints("users")
    )


def upgrade() -> None:
    if _ppgs_has_override():
        with op.batch_alter_table("ppgs", schema=None) as batch_op:
            batch_op.drop_column("status_mapeamento_override")

    if not _users_email_unique():
        dupes = list(
            op.get_bind().execute(
                sa.text(
                    "SELECT email FROM users WHERE email IS NOT NULL "
                    "GROUP BY email HAVING COUNT(*) > 1"
                )
            )
        )
        if dupes:
            raise RuntimeError(
                f"users.email possui duplicatas {dupes} — resolva antes de criar uq_users_email"
            )
        with op.batch_alter_table("users", schema=None) as batch_op:
            batch_op.create_unique_constraint("uq_users_email", ["email"])


def downgrade() -> None:
    if _users_email_unique():
        with op.batch_alter_table("users", schema=None) as batch_op:
            batch_op.drop_constraint("uq_users_email", type_="unique")

    if not _ppgs_has_override():
        with op.batch_alter_table("ppgs", schema=None) as batch_op:
            batch_op.add_column(sa.Column("status_mapeamento_override", sa.VARCHAR(), nullable=True))
