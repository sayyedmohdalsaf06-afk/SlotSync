"""Track code sends independently of challenge lifetime, including decoy resets."""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE email_send_log (
            address_key bytea NOT NULL,
            sent_at timestamptz NOT NULL,
            PRIMARY KEY (address_key, sent_at)
        )
    """)
    op.create_index("email_send_expiry", "email_send_log", ["sent_at"])
    op.create_index("challenge_expiry", "email_challenges", ["expires_at"])


def downgrade() -> None:
    op.drop_index("challenge_expiry", table_name="email_challenges")
    op.drop_table("email_send_log")
