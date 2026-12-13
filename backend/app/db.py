from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import ORMExecuteState, Session, sessionmaker
from sqlalchemy.sql.elements import TextClause
from sqlalchemy.sql.schema import Table
from sqlalchemy.sql.visitors import iterate

from app.config import get_settings

engine = create_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class PrivateNoteGuardError(RuntimeError):
    pass


def _is_private_notes_table(element: object) -> bool:
    if isinstance(element, Table) and element.name == "private_notes":
        return True
    for attr in ("table", "local_table", "persist_selectable"):
        candidate = getattr(element, attr, None)
        if isinstance(candidate, Table) and candidate.name == "private_notes":
            return True
    return False


def _compiled_sql(statement: object) -> str:
    compile_sql = getattr(statement, "compile", None)
    if callable(compile_sql):
        try:
            return str(compile_sql()).lower()
        except Exception:
            pass
    try:
        return str(statement).lower()
    except Exception:
        return ""


def _touches_private_notes(statement: object) -> bool:
    if isinstance(statement, TextClause):
        return "private_notes" in str(statement).lower()
    try:
        for element in iterate(statement):
            if _is_private_notes_table(element):
                return True
    except Exception:
        pass
    return "private_notes" in _compiled_sql(statement)


def _guard_private_notes(orm_execute_state: ORMExecuteState) -> None:
    from app.services.private_notes import QUERY_FLAG

    if orm_execute_state.execution_options.get(QUERY_FLAG) is True:
        return
    if _touches_private_notes(orm_execute_state.statement):
        raise PrivateNoteGuardError("private_notes query is not allowed")


event.listen(Session, "do_orm_execute", _guard_private_notes)


def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
