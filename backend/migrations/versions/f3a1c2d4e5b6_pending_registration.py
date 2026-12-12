"""Hold pending registration details until email verification completes."""

from alembic import op
import sqlalchemy as sa

revision = "f3a1c2d4e5b6"
down_revision = "d845ca043003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("email_challenges", sa.Column("pending_name", sa.String(100)))
    op.add_column("email_challenges", sa.Column("pending_mobile", sa.String(10)))
    op.add_column("email_challenges", sa.Column("pending_password_hash", sa.String(255)))


def downgrade() -> None:
    op.drop_column("email_challenges", "pending_password_hash")
    op.drop_column("email_challenges", "pending_mobile")
    op.drop_column("email_challenges", "pending_name")
