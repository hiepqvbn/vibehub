from pathlib import Path

from alembic import context
from alembic.script import ScriptDirectory

from app import models
from app.core.config import Settings
from app.db.database import backup_sqlite, engine_for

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
            if engine.dialect.name == "sqlite":
                # Batch changes to users must preserve the dependent sessions and listings.
                connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
                connection.commit()
                try:
                    with connection.begin():
                        connection.exec_driver_sql("BEGIN IMMEDIATE")
                        context.configure(connection=connection, target_metadata=models.Base.metadata, render_as_batch=True)
                        database = engine.url.database
                        if database not in (None, "", ":memory:") and (
                            set(context.get_context().get_current_heads()) != set(ScriptDirectory.from_config(config).get_heads())
                            and connection.exec_driver_sql(
                                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' LIMIT 1"
                            ).first()
                        ):
                            backup_sqlite(Path(database))
                        context.run_migrations()
                        if connection.exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
                            raise RuntimeError("Migration would leave broken foreign keys.")
                finally:
                    connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                    connection.commit()
            else:
                context.configure(connection=connection, target_metadata=models.Base.metadata)
                with context.begin_transaction():
                    context.run_migrations()
    finally:
        if supplied_engine is None:
            engine.dispose()


run_migrations()
