"""Add delivery tracking and manager decision history."""

from alembic import op
import sqlalchemy as sa

revision = "b631a7d21001"
down_revision = ("d90e6c52b47a", "e94c6d1a2b3f")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("delivery_status", sa.String(24), nullable=False, server_default="UNKNOWN"))
    op.add_column("orders", sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("orders", sa.Column("cancellation_status", sa.String(24), nullable=True))
    op.add_column("orders", sa.Column("cancellation_review_status", sa.String(24), nullable=True))
    op.add_column("orders", sa.Column("return_status", sa.String(24), nullable=True))
    op.add_column("orders", sa.Column("refund_status", sa.String(24), nullable=True))
    op.create_table(
        "order_decisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.order_id"), nullable=False),
        sa.Column("manager_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("order_decisions")
    for column in ("refund_status", "return_status", "cancellation_review_status", "cancellation_status", "delivered_at", "delivery_status"):
        op.drop_column("orders", column)
