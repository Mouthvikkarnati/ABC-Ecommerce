"""Add email verification, password reset and transactional email delivery."""

from alembic import op
import sqlalchemy as sa

revision = "d845ca043003"
down_revision = "c734b9e32002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("users", sa.Column("auth_version", sa.Integer(), nullable=False, server_default="0"))
    op.create_table(
        "email_challenges",
        sa.Column("challenge_id", sa.String(36), primary_key=True),
        sa.Column("scope_key", sa.String(64), nullable=False, unique=True),
        sa.Column("purpose", sa.String(24), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id")),
        sa.Column("checkout_id", sa.String(100), sa.ForeignKey("checkout_attempts.idempotency_key")),
        sa.Column("payload_digest", sa.String(64)),
        sa.Column("total_amount", sa.Numeric(12, 2)),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("send_count", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True)),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("reset_token_hash", sa.String(64)),
        sa.Column("reset_expires_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "otp_rate_limits",
        sa.Column("scope_key", sa.String(64), primary_key=True),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
    )
    op.create_table(
        "customer_emails",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.order_id"), nullable=False),
        sa.Column("event", sa.String(24), nullable=False),
        sa.Column("recipient", sa.String(255), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(64)),
        sa.UniqueConstraint("order_id", "event", name="uq_customer_email_event"),
    )


def downgrade() -> None:
    op.drop_table("customer_emails")
    op.drop_table("otp_rate_limits")
    op.drop_table("email_challenges")
    op.drop_column("users", "auth_version")
    op.drop_column("users", "email_verified")
