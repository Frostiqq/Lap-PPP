import os
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import URL

from hotel_booking.database import Base

config = context.config
url = os.getenv("HOTEL_DB_URL")
if not url:
    database_path = os.getenv("HOTEL_DB")
    if database_path:
        url = URL.create("sqlite", database=Path(database_path).as_posix()).render_as_string(
            hide_password=False,
        )
    else:
        url = config.get_main_option("sqlalchemy.url") or "sqlite:///hotel.db"

if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()
