"""Add an active status flag to user accounts."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e94c6d1a2b3f"
down_revision: Union[str, Sequence[str], None] = "f7e26f920101"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "is_active")
