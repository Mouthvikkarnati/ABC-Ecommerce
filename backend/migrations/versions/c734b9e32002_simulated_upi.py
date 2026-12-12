"""Persist checkout payment method and allow non-card simulator results."""

from alembic import op
import sqlalchemy as sa

revision = "c734b9e32002"
down_revision = "b631a7d21001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "checkout_attempts",
        sa.Column("payment_method", sa.String(10), nullable=False, server_default="Card"),
    )
    op.execute(
        "UPDATE checkout_attempts SET payment_method = 'COD' "
        "WHERE order_id IN (SELECT order_id FROM orders WHERE payment_method = 'COD')"
    )
    with op.batch_alter_table("payment_verifications") as batch:
        batch.alter_column("card_last4", existing_type=sa.String(4), nullable=True)


def downgrade() -> None:
    if op.get_bind().execute(sa.text(
        "SELECT 1 FROM payment_verifications WHERE card_last4 IS NULL LIMIT 1"
    )).first():
        raise RuntimeError("Cannot downgrade while UPI payment verifications exist")
    with op.batch_alter_table("payment_verifications") as batch:
        batch.alter_column("card_last4", existing_type=sa.String(4), nullable=False)
    op.drop_column("checkout_attempts", "payment_method")
