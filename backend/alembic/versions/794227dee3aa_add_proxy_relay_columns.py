"""add proxy relay columns

Revision ID: 794227dee3aa
Revises: 13e3d41eb899
Create Date: 2026-12-14 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "794227dee3aa"
down_revision: str | Sequence[str] | None = "13e3d41eb899"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RELAY_COLUMNS = (
    "relay_host",
    "relay_port",
    "relay_mountpoint",
    "relay_user",
    "relay_password",
)


def upgrade() -> None:
    """Добавить relay-колонки в ``proxies``, если их ещё нет.

    Идемпотентно: на dev-БД, созданной через ``create_all`` до появления
    relay-полей, ``stamp`` ставил версию ревизии без фактических колонок,
    поэтому ``upgrade head`` был no-op и ``_restore_proxies`` падал с
    ``no such column: proxies.relay_host``.
    """
    existing = {col["name"] for col in sa.inspect(op.get_bind()).get_columns("proxies")}
    columns = (
        sa.Column("relay_host", sa.String(length=255), nullable=True),
        sa.Column("relay_port", sa.Integer(), nullable=True),
        sa.Column("relay_mountpoint", sa.String(length=50), nullable=True),
        sa.Column("relay_user", sa.String(length=50), nullable=True),
        sa.Column("relay_password", sa.String(length=128), nullable=True),
    )
    for column in columns:
        if column.name not in existing:
            op.add_column("proxies", column)


def downgrade() -> None:
    """Удалить relay-колонки из ``proxies``."""
    existing = {col["name"] for col in sa.inspect(op.get_bind()).get_columns("proxies")}
    with op.batch_alter_table("proxies", schema=None) as batch_op:
        for name in RELAY_COLUMNS:
            if name in existing:
                batch_op.drop_column(name)
