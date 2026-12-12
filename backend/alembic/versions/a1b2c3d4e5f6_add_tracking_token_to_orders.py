"""add_tracking_token_to_orders

Revision ID: a1b2c3d4e5f6
Revises: 0b88eef49f57
Create Date: 2026-12-11 17:05:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import context, op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "0b88eef49f57"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if not context.is_offline_mode():
        bind = op.get_bind()
        inspector = sa.inspect(bind)
        if "orders" in inspector.get_table_names():
            columns = [c["name"] for c in inspector.get_columns("orders")]
            if "tracking_token" in columns:
                return
    op.add_column("orders", sa.Column("tracking_token", sa.String(length=255), nullable=True))


def downgrade() -> None:
    if not context.is_offline_mode():
        bind = op.get_bind()
        inspector = sa.inspect(bind)
        if "orders" in inspector.get_table_names():
            columns = [c["name"] for c in inspector.get_columns("orders")]
            if "tracking_token" not in columns:
                return
    op.drop_column("orders", "tracking_token")
