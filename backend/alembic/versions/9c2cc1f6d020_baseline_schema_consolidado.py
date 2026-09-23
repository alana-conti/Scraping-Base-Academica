"""baseline schema consolidado

Revision marcador no-op: o schema vigente já está consolidado no banco de
desenvolvimento/produção (academic_data.db, Git LFS) no commit f221ea3.
Efeitos dos scripts removidos backend/scripts/migrate_*.py
(2gram_columns, cited_references, multi_author) + _ensure_openalex_schema
já aplicados — ver histórico do git. Revisions futuras partem daqui.

Drifts conhecidos (models.py vs academic_data.db, candidatas à próxima
revision — `alembic check` os reporta até lá):
- ppgs.status_mapeamento_override existe no banco, sem referência no código;
- users.email é unique nos models, sem constraint UNIQUE no banco.
Ruído de reflexão do SQLite (modify_nullable em PK) é filtrado em env.py.

Revision ID: 9c2cc1f6d020
Revises:
Create Date: 2026-09-18 14:54:02.702557

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '9c2cc1f6d020'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
