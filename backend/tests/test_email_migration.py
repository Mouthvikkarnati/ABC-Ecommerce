"""Verify the email migration preserves existing users and rolls back cleanly."""

import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
import sqlalchemy as sa


def test_email_migration_upgrade_and_downgrade(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "email_migration",
        Path(__file__).parents[1] / "migrations" / "versions" / "d845ca043003_email_verification.py",
    )
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'migration.db'}")
    legacy = sa.MetaData()
    sa.Table("users", legacy, sa.Column("user_id", sa.Integer, primary_key=True))
    sa.Table("orders", legacy, sa.Column("order_id", sa.Integer, primary_key=True))
    sa.Table("checkout_attempts", legacy, sa.Column("idempotency_key", sa.String(100), primary_key=True))
    legacy.create_all(engine)
    try:
        with engine.begin() as connection:
            connection.execute(sa.text("INSERT INTO users (user_id) VALUES (1)"))
            with Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()
            row = connection.execute(sa.text("SELECT email_verified, auth_version FROM users WHERE user_id = 1")).one()
            assert tuple(row) == (1, 0)
            assert {"email_challenges", "otp_rate_limits", "customer_emails"} <= set(sa.inspect(connection).get_table_names())
            with Operations.context(MigrationContext.configure(connection)):
                migration.downgrade()
            assert connection.execute(sa.text("SELECT user_id FROM users")).scalar_one() == 1
            assert set(sa.inspect(connection).get_table_names()) == {"users", "orders", "checkout_attempts"}
    finally:
        engine.dispose()
