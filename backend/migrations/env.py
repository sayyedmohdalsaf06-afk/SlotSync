from alembic import context
from sqlalchemy import create_engine, pool

from app.config import DatabaseSettings


def migrate(connection):
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


supplied = context.config.attributes.get("connection")
if supplied is not None:
    migrate(supplied)
else:
    engine = create_engine(DatabaseSettings().database_url, poolclass=pool.NullPool)
    with engine.connect() as conn:
        migrate(conn)
