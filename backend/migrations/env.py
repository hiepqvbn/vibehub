from alembic import context

from app import models
from app.core.config import Settings
from app.db.database import engine_for

config = context.config


def run_migrations():
    if context.is_offline_mode():
        context.configure(
            url=Settings().db_url.render_as_string(hide_password=False),
            target_metadata=models.Base.metadata,
            literal_binds=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    supplied_engine = config.attributes.get("engine")
    engine = supplied_engine or engine_for(Settings())
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=models.Base.metadata,
                render_as_batch=engine.dialect.name == "sqlite",
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        if supplied_engine is None:
            engine.dispose()


run_migrations()
