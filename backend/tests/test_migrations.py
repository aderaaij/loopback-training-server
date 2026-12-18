"""The migrations: one line from the first to the last, and a database built
by them that is the one the models describe.

The rest of the suite builds its schema from the models (conftest.py), so
it says nothing about the migrations, and they are what a real server runs
at start-up (`alembic upgrade head` in scripts/start.sh). Two things can go
wrong there:

- **The graph.** Two branches that each add a migration on top of the same
  one merge without a conflict (two new files), and leave two heads:
  `alembic upgrade head` then refuses to choose and the server does not
  start. A revision id that is already taken merges just as quietly. The
  ids here are written by hand, so that happens, and Alembic's own words
  for it point elsewhere ("Cycle is detected in revisions", then every id
  there is). Before this file a few backup tests failed on such a graph,
  because they happen to ask Alembic for its head; the test here says
  which files are at fault.
- **Drift.** A constraint written in a migration and not on the model is
  one the test database does not have: `workout_feedback.reason` accepted
  "sick" in the tests while the real database answered 500. The other way
  round, a column added to a model without a migration passes every other
  test and fails on the first request after an upgrade. Nothing else in
  the suite runs a migration.
"""

import ast
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, make_url, text

from app.config import get_settings

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"
MIGRATED_DB_NAME = "training_api_migrations_test"


def alembic_config() -> Config:
    # Without the ini file: its logging section would be applied to the
    # whole test run, and its script location depends on the working
    # directory.
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    return cfg


# ── the graph ───────────────────────────────────────────────────────────────


def _declared(path: Path) -> dict:
    """`revision` and `down_revision` as a migration file states them, read
    from the source: Alembic itself drops one of two files with the same id
    before anyone can ask it."""
    found = {}
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign):
            names, value = [t.id for t in node.targets if isinstance(t, ast.Name)], node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            names, value = [node.target.id], node.value
        else:
            continue
        for name in names:
            if name in ("revision", "down_revision"):
                found[name] = ast.literal_eval(value)
    assert "revision" in found and "down_revision" in found, f"{path.name} does not say its revision and down_revision"
    return found


def _parents(down_revision) -> tuple[str, ...]:
    if down_revision is None:
        return ()
    return (down_revision,) if isinstance(down_revision, str) else tuple(down_revision)


def _graph_problems(files: dict[str, dict]) -> list[str]:
    """What is wrong with a set of migrations, in words. `files` maps a file
    name to its `revision` and `down_revision`."""
    problems = []
    by_id: dict[str, list[str]] = {}
    for name, declared in files.items():
        by_id.setdefault(declared["revision"], []).append(name)
    for revision, names in sorted(by_id.items()):
        if len(names) > 1:
            problems.append(
                f"revision id {revision} is used by {len(names)} files ({', '.join(sorted(names))}): "
                "Alembic warns and then stops on something else (a cycle, or two heads). "
                "Give the newer file an id of its own."
            )
    for name, declared in sorted(files.items()):
        for parent in _parents(declared["down_revision"]):
            if parent not in by_id:
                problems.append(f"{name} follows {parent}, which no migration has as its revision")
    followed = {parent for declared in files.values() for parent in _parents(declared["down_revision"])}
    heads = sorted(name for name, declared in files.items() if declared["revision"] not in followed)
    if len(heads) != 1:
        problems.append(
            f"{len(heads)} migrations have nothing after them ({', '.join(heads)}): there has to be exactly one. "
            "`alembic upgrade head` stops on more than one and the server does not start. "
            "Point the down_revision of the one added last at the other."
        )
    bases = sorted(name for name, declared in files.items() if not _parents(declared["down_revision"]))
    if len(bases) != 1:
        problems.append(f"{len(bases)} migrations have no down_revision ({', '.join(bases)}): only the first may")
    return problems


def _files() -> dict[str, dict]:
    return {path.name: _declared(path) for path in sorted((MIGRATIONS / "versions").glob("*.py"))}


def test_the_migrations_are_one_line_from_first_to_last():
    files = _files()
    assert len(files) > 30  # the folder was found
    problems = _graph_problems(files)
    assert not problems, "\n".join(problems)

    # And Alembic reads them the same way: one head, every file on the way
    # from it to the start.
    script = ScriptDirectory.from_config(alembic_config())
    assert len(script.get_heads()) == 1
    assert sorted(r.revision for r in script.walk_revisions()) == sorted(d["revision"] for d in files.values())


def test_the_graph_check_sees_what_has_gone_wrong_before():
    """The check itself, on graphs with each fault in them."""
    line = {
        "1_first.py": {"revision": "aaa", "down_revision": None},
        "2_second.py": {"revision": "bbb", "down_revision": "aaa"},
        "3_third.py": {"revision": "ccc", "down_revision": "bbb"},
    }
    assert _graph_problems(line) == []

    # Two branches each added a migration after the same one.
    (problem,) = _graph_problems({**line, "3_other.py": {"revision": "ddd", "down_revision": "bbb"}})
    assert "2 migrations have nothing after them (3_other.py, 3_third.py)" in problem

    # A new file took an id that main already used.
    problems = _graph_problems({**line, "4_fourth.py": {"revision": "bbb", "down_revision": "ccc"}})
    assert any("revision id bbb is used by 2 files (2_second.py, 4_fourth.py)" in p for p in problems)

    # A file that follows a revision nobody has (a typo, or a file left out).
    problems = _graph_problems({**line, "4_fourth.py": {"revision": "ddd", "down_revision": "ccd"}})
    assert any("4_fourth.py follows ccd, which no migration has" in p for p in problems)

    # A merge migration joins two heads and is fine.
    merged = {
        **line,
        "3_other.py": {"revision": "ddd", "down_revision": "bbb"},
        "4_merge.py": {"revision": "eee", "down_revision": ("ccc", "ddd")},
    }
    assert _graph_problems(merged) == []


# ── a database built by the migrations, against the models ─────────────────

_COLUMNS = """
    SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
           pg_get_expr(d.adbin, d.adrelid)
    FROM pg_attribute a
    JOIN pg_class c ON c.oid = a.attrelid
    JOIN pg_namespace n ON n.oid = c.relnamespace
    LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
    WHERE n.nspname = 'public' AND c.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped
      AND c.relname <> 'alembic_version'
"""
_CONSTRAINTS = """
    SELECT rel.relname, con.contype::text, con.conname, pg_get_constraintdef(con.oid)
    FROM pg_constraint con
    JOIN pg_class rel ON rel.oid = con.conrelid
    JOIN pg_namespace n ON n.oid = rel.relnamespace
    WHERE n.nspname = 'public' AND rel.relname <> 'alembic_version'
"""
_INDEXES = """
    SELECT tablename, indexname, indexdef FROM pg_indexes
    WHERE schemaname = 'public' AND tablename <> 'alembic_version'
"""


def _schema(engine) -> dict:
    """What a database holds, in a form two databases can be compared in."""
    with engine.connect() as c:
        columns = {(table, column): (kind, notnull, default) for table, column, kind, notnull, default in c.execute(text(_COLUMNS))}
        constraints = {}
        for table, kind, name, definition in c.execute(text(_CONSTRAINTS)):
            # A foreign key is the same one under any name. The others are
            # named in code (`ON CONFLICT ON CONSTRAINT …`), so theirs count.
            key = (table, definition) if kind == "f" else (table, name, definition)
            constraints[key] = f"{table}.{name}"
        # An index is the same one under any name.
        indexes = {(table, definition.replace(name, "?", 1)): f"{table}.{name}" for table, name, definition in c.execute(text(_INDEXES))}
    return {"columns": columns, "constraints": constraints, "indexes": indexes}


def _differences(migrated: dict, models: dict) -> set[tuple[str, ...]]:
    found: set[tuple[str, ...]] = set()
    for table in {t for t, _ in migrated["columns"]} ^ {t for t, _ in models["columns"]}:
        found.add(("table", "migrations" if any(t == table for t, _ in migrated["columns"]) else "models", table))
    both_tables = {t for t, _ in migrated["columns"]} & {t for t, _ in models["columns"]}
    for key in set(migrated["columns"]) | set(models["columns"]):
        table, column = key
        if table not in both_tables:
            continue
        ours, theirs = migrated["columns"].get(key), models["columns"].get(key)
        if ours is None or theirs is None:
            found.add(("column", "migrations" if theirs is None else "models", f"{table}.{column}"))
            continue
        for what, a, b in zip(("type", "not null", "default"), ours, theirs):
            if a != b:
                found.add((what, f"{table}.{column}", f"migrations: {a}", f"models: {b}"))
    for what in ("constraints", "indexes"):
        for key in set(migrated[what]) ^ set(models[what]):
            if key[0] not in both_tables:
                continue
            side = "migrations" if key in migrated[what] else "models"
            found.add((what[:-2] if what == "indexes" else "constraint", side, (migrated[what].get(key) or models[what].get(key)), key[-1]))
    return found


# Differences that exist today and do no harm, each for the reason given. The
# test fails when one of them is gone too, so the list cannot outlive them.
# A new difference does not belong here unless it is as harmless as these:
# write the migration, or mirror the migration on the model.
_KNOWN = {
    # The migrations gave these columns a default in the database; the models
    # give it in Python (`default=`), which every insert the server makes
    # goes through.
    ("default", "users.role", "migrations: 'user'::character varying", "models: None"): "Python default",
    ("default", "users.is_active", "migrations: true", "models: None"): "Python default",
    ("default", "users.display_name", "migrations: ''::text", "models: None"): "Python default",
    ("default", "api_tokens.name", "migrations: ''::text", "models: None"): "Python default",
    ("default", "plan_note.importance", "migrations: 2", "models: None"): "Python default",
    ("default", "oauth_authorizations.redirect_uri_provided_explicitly", "migrations: true", "models: None"): "Python default",
    # Unique either way: a unique constraint plus a plain index in the
    # migrations, one unique index from the models.
    ("constraint", "migrations", "users.uq_users_username", "UNIQUE (username)"): "unique index in the models",
    ("index", "migrations", "users.ix_users_username", "CREATE INDEX ? ON public.users USING btree (username)"): "unique index in the models",
    ("constraint", "migrations", "api_tokens.uq_api_tokens_token_hash", "UNIQUE (token_hash)"): "unique index in the models",
    ("index", "migrations", "api_tokens.ix_api_tokens_token_hash", "CREATE INDEX ? ON public.api_tokens USING btree (token_hash)"): "unique index in the models",
    # Indexes only real databases have. Nothing depends on them being absent.
    ("index", "migrations", "daily_nutrition.ix_daily_nutrition_user_date", "CREATE INDEX ? ON public.daily_nutrition USING btree (user_id, date)"): "extra index",
    ("index", "migrations", "workout_action.ix_workout_action_created_at", "CREATE INDEX ? ON public.workout_action USING btree (created_at)"): "extra index",
}


@pytest.fixture(scope="module")
def migrated_engine():
    """A database of its own, built the way a server builds one: every
    migration in order, through migrations/env.py."""
    settings = get_settings()
    base_uri = settings.db_uri
    uri = base_uri.rsplit("/", 1)[0] + "/" + MIGRATED_DB_NAME
    maintenance = create_engine(base_uri.rsplit("/", 1)[0] + "/postgres", isolation_level="AUTOCOMMIT")
    with maintenance.connect() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS {MIGRATED_DB_NAME} WITH (FORCE)"))
        c.execute(text(f"CREATE DATABASE {MIGRATED_DB_NAME}"))

    # env.py takes the address from the settings.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "database_url", uri)
        command.upgrade(alembic_config(), "head")

    engine = create_engine(uri)
    yield engine
    engine.dispose()
    with maintenance.connect() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS {MIGRATED_DB_NAME} WITH (FORCE)"))
    maintenance.dispose()


def test_env_reads_an_address_with_a_percent_encoded_password(engine, monkeypatch):
    """A hosted database's password can hold characters that are written
    percent-encoded in its address (p%40ss for p@ss). Alembic's config reads
    % as the start of an interpolation, so env.py has to hand the address over
    with every % doubled: 'invalid interpolation syntax' otherwise, and the
    server does not start. `engine` makes sure the database exists."""
    url = make_url(get_settings().db_uri)
    if not url.password:
        pytest.skip("the test database's address has no password to encode")
    encoded = "".join(f"%{byte:02X}" for byte in url.password.encode())
    uri = url.set(password="PASSWORD", database="training_api_test").render_as_string(hide_password=False)
    monkeypatch.setattr(get_settings(), "database_url", uri.replace("PASSWORD", encoded, 1))
    command.current(alembic_config())  # loads env.py, which connects with the address


def test_the_migrations_reach_their_head_on_an_empty_database(migrated_engine):
    with migrated_engine.connect() as c:
        at = c.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
    assert at == [ScriptDirectory.from_config(alembic_config()).get_current_head()]


def test_a_migrated_database_is_the_one_the_models_describe(migrated_engine, engine):
    """`engine` is the suite's own database, built from the models."""
    differences = _differences(_schema(migrated_engine), _schema(engine))

    new = sorted(differences - set(_KNOWN))
    assert not new, (
        "The migrations and the models describe different databases, and the rest of the suite "
        "only ever sees the models' one. Either a model changed without a migration "
        "(`make create_migration m=...`), or a migration made something the model does not mirror:\n"
        + "\n".join("  " + " | ".join(d) for d in new)
    )
    gone = sorted(set(_KNOWN) - differences)
    assert not gone, "No longer different, so take them off _KNOWN:\n" + "\n".join("  " + " | ".join(d) for d in gone)
