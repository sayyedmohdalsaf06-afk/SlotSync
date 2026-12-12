"""Create accounts, workshops, seats and reservations."""

from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    sql = Path(__file__).parents[1] / "0001.sql"
    op.get_bind().exec_driver_sql(sql.read_text())


def downgrade() -> None:
    for table in (
        "login_limits",
        "reservations",
        "seats",
        "workshops",
        "email_challenges",
        "students",
    ):
        op.drop_table(table)
