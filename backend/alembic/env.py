"""Alembic env — espelha a regra de URL de backend/database/connection.py.

Nunca importa backend.main (tem side effects: create_all, seed de admin).
Só models (metadata) + connection (URL/engine), ambos sem side effects.
"""

import os
import sys

from alembic import context
from sqlalchemy import engine_from_config, pool

# Garante import do pacote `backend` quando o CWD é a raiz do projeto.
_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from backend.database import connection  # noqa: E402
from backend.database.models import Base  # noqa: E402

config = context.config

# Mesma resolução de URL do runtime: env DATABASE_URL ou default p/ o .db da raiz.
config.set_main_option("sqlalchemy.url", connection.DATABASE_URL)

target_metadata = Base.metadata


def _filter_pk_nullable_noise(context, rev, revisions):
    """Descarta ops modify_nullable em PK single-col.

    Ruído conhecido de reflexão do SQLite: PRAGMA table_info reporta
    INTEGER PRIMARY KEY ... AUTOINCREMENT como nullable, o metadata diz
    NOT NULL — diff fantasma a cada autogenerate/check. Alteração real de
    nulabilidade em PK é DDL-neutra no SQLite, então nada se perde.
    Vale para `revision --autogenerate` e para `check` (ambos passam aqui).
    """
    from alembic.operations import ops as alembic_ops

    pk_cols = {
        (t.name, c.name)
        for t in target_metadata.tables.values()
        if len(t.primary_key.columns) == 1
        for c in t.primary_key.columns
    }

    def _is_pk_nullable_only(op):
        # getattr defensivo: nomes de attrs variam entre versões do Alembic
        # (pinado em backend/requirements.txt); o isinstance acima é o gate real.
        return (
            isinstance(op, alembic_ops.AlterColumnOp)
            and getattr(op, "modify_nullable", None) is not None
            and getattr(op, "modify_type", None) is None
            and getattr(op, "modify_name", None) is None
            and getattr(op, "modify_server_default", False) is False
            and getattr(op, "modify_comment", None) in (None, False)
            and (getattr(op, "table_name", None), getattr(op, "column_name", None))
            in pk_cols
        )

    def _clean(op_list):
        kept = []
        for op in op_list:
            if isinstance(op, alembic_ops.ModifyTableOps):
                op.ops = [s for s in op.ops if not _is_pk_nullable_only(s)]
                if op.ops:
                    kept.append(op)
            elif not _is_pk_nullable_only(op):
                kept.append(op)
        return kept

    for script in revisions:
        for upgrade_ops in script.upgrade_ops_list:
            upgrade_ops.ops = _clean(upgrade_ops.ops)
        for downgrade_ops in script.downgrade_ops_list:
            downgrade_ops.ops = _clean(downgrade_ops.ops)


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=False,
        compare_server_default=False,
        process_revision_directives=_filter_pk_nullable_noise,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as conn:
        context.configure(
            connection=conn,
            target_metadata=target_metadata,
            render_as_batch=True,  # obrigatório p/ ALTERs futuros em SQLite
            compare_type=False,
            compare_server_default=False,
            process_revision_directives=_filter_pk_nullable_noise,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
