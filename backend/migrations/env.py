from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.config import get_settings
from app.database import Base, use_utc
from app.models import Workout, WorkoutAction, WorkoutFeedback, WorkoutInventory, WorkoutQueue  # noqa: F401

config = context.config
# Alembic's config runs ConfigParser interpolation, which reads a % as the
# start of one: a password written percent-encoded in the address (p%40ss
# for p@ss, as hosted databases hand them out) would fail to load. Doubled,
# it reads back as the address itself.
config.set_main_option("sqlalchemy.url", get_settings().db_uri.replace("%", "%%"))

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # In UTC, as the server's own connections: a migration that turns an
    # instant into a day or a plain timestamp gives every install the same.
    connectable = use_utc(
        engine_from_config(
            config.get_section(config.config_ini_section, {}),
            prefix="sqlalchemy.",
            poolclass=pool.NullPool,
        )
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
