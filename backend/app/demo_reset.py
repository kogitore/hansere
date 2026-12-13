import os
import sys

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.config import get_settings
from app.seed import _required_passwords, load_seed

DEMO_RESET_ENV = "HANSERE_DEMO_RESET"
DEMO_MARKER = "hansere-demo-reset:v1"
KEPT_TABLES = frozenset({"alembic_version"})
DEFAULT_SCORING_WEIGHTS = (
    ("quality", "40.00"),
    ("price", "25.00"),
    ("on_time", "15.00"),
    ("fill_rate", "8.00"),
    ("lead_time", "6.00"),
    ("lead_time_stability", "6.00"),
)
EXIT_REFUSED = 3


def operator_opt_in() -> bool:
    return os.environ.get(DEMO_RESET_ENV) == "1"


def database_marker(connection: Connection) -> str | None:
    value = connection.scalar(
        text(
            "SELECT shobj_description(oid, 'pg_database') FROM pg_database "
            "WHERE datname = current_database()"
        )
    )
    return None if value is None else str(value)


def demo_guard_failures(connection: Connection) -> list[str]:
    failures: list[str] = []
    if not operator_opt_in():
        failures.append(f"{DEMO_RESET_ENV}=1 is not set")
    marker = database_marker(connection)
    if marker != DEMO_MARKER:
        found = "no marker" if marker is None else f"marker {marker!r}"
        failures.append(
            f"database {connection.engine.url.database!r} is not marked as the demo database "
            f"({found}; expected the database comment {DEMO_MARKER!r})"
        )
    return failures


def app_tables(connection: Connection) -> list[str]:
    names = inspect(connection).get_table_names(schema="public")
    return sorted(name for name in names if name not in KEPT_TABLES)


def wipe_app_tables(connection: Connection) -> None:
    tables = app_tables(connection)
    if not tables:
        return
    quoted = ", ".join(connection.dialect.identifier_preparer.quote(name) for name in tables)
    connection.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))


def restore_default_scoring_weights(session: Session) -> None:
    session.execute(text("DELETE FROM scoring_weights"))
    for dimension, weight in DEFAULT_SCORING_WEIGHTS:
        session.execute(
            text("INSERT INTO scoring_weights (dimension, weight) VALUES (:dimension, :weight)"),
            {"dimension": dimension, "weight": weight},
        )


def after_seed(session: Session) -> None:
    return


def reset_to_seed(session: Session, passwords: dict[str, str]) -> str:
    wipe_app_tables(session.connection())
    restore_default_scoring_weights(session)
    summary = load_seed(session, passwords)
    after_seed(session)
    return summary


def main() -> int:
    passwords = _required_passwords()
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as probe:
            failures = demo_guard_failures(probe)
        if failures:
            for failure in failures:
                print(f"demo-reset refused: {failure}", file=sys.stderr)
            print("demo-reset refused: nothing was changed", file=sys.stderr)
            return EXIT_REFUSED
        with Session(engine) as session:
            summary = reset_to_seed(session, passwords)
            session.commit()
    finally:
        engine.dispose()
    print(f"demo-reset done: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
