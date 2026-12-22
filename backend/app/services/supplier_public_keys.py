import re
import warnings
from datetime import UTC, datetime, timedelta

from pysequoia import Cert
from pysequoia.packet import PacketPile, Tag
from sqlalchemy import and_, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, object_session

from app import schemas
from app.errors import ConflictError, DomainError, ForbiddenError, NotFoundError
from app.models import tables
from app.services.access import scoped_supplier_id
from app.services.pagination import page, paginate_scalars
from app.services.transactions import write_transaction

MAX_BODY_BYTES = 270336
MAX_TEXT_BYTES = 262144
MAX_LINE_BYTES = 4096
_BIGINT_MIN = -9223372036854775808
_BIGINT_MAX = 9223372036854775807
_FINGERPRINT = re.compile(r"^[0-9a-f]{40}$")
_FINGERPRINT_HELD = "uq_supplier_public_keys_fingerprint_held"
_ONE_ACTIVE = "uq_supplier_public_keys_one_active"
_OBJECT_KIND = "supplier_public_key"
_LOCK_KEYS = (
    "SELECT id FROM supplier_public_keys WHERE supplier_id = :supplier_id ORDER BY id FOR UPDATE"
)
_PENDING_DAYS = 7


class _Parsed:
    def __init__(
        self,
        secret: bool,
        fingerprint: str | None,
        expires: datetime | None,
        algorithm: str | None,
    ) -> None:
        self.secret = secret
        self.fingerprint = fingerprint
        self.expires = expires
        self.algorithm = algorithm


class _JsonMap(dict[object, object]):
    def __init__(self, pairs: list[tuple[object, object]]) -> None:
        discarded: list[object] = []
        built: dict[object, object] = {}
        for key, value in pairs:
            if key in built:
                discarded.append(built[key])
            built[key] = value
        super().__init__(built)
        self.discarded = discarded


def json_pairs(pairs: list[tuple[object, object]]) -> _JsonMap:
    return _JsonMap(pairs)


def _nested_values(value: object) -> list[object]:
    if isinstance(value, list):
        return list(value)
    if isinstance(value, dict):
        nested: list[object] = list(value.keys())
        nested.extend(value.values())
        if isinstance(value, _JsonMap):
            nested.extend(value.discarded)
        return nested
    return []


def secret_key_armor(value: object) -> bool:
    private_header = "-----BEGIN PGP " + "PRIVATE" + " KEY BLOCK-----"
    secret_header = "-----BEGIN PGP " + "SECRET" + " KEY BLOCK-----"
    stack = [value]
    while stack:
        current = stack.pop()
        if isinstance(current, str):
            if private_header in current or secret_header in current:
                return True
            continue
        stack.extend(_nested_values(current))
    return False


def _encoded_length(value: str) -> int:
    return len(value.encode("utf-8", errors="surrogatepass"))


def text_too_large(value: object) -> bool:
    stack = [value]
    while stack:
        current = stack.pop()
        if isinstance(current, str):
            if _encoded_length(current) > MAX_TEXT_BYTES:
                return True
            if any(_encoded_length(line) > MAX_LINE_BYTES for line in current.split("\n")):
                return True
            continue
        stack.extend(_nested_values(current))
    return False


def reject_secret_material(
    session: Session,
    user: tables.User,
    supplier_id: int,
    armored: object,
    has_secret_keys: bool,
) -> None:
    if secret_key_armor(armored) or has_secret_keys:
        with write_transaction(session):
            session.add(
                _audit(
                    now=datetime.now(UTC),
                    user_id=user.id,
                    supplier_id=supplier_id,
                    action="reject",
                    outcome="failure",
                    failure_class="secret_key",
                    fingerprint=None,
                    object_id=None,
                )
            )
        raise DomainError(422, "invalid_public_key", "A public key is required") from None


def require_visible_supplier(
    session: Session,
    user: tables.User,
    supplier_id: int,
) -> tables.Supplier:
    scope = scoped_supplier_id(user)
    if scope is not None and scope != supplier_id:
        raise NotFoundError("Supplier not found")
    supplier = session.get(tables.Supplier, supplier_id)
    if supplier is None:
        raise NotFoundError("Supplier not found")
    return supplier


def list_supplier_public_keys(
    session: Session,
    user: tables.User,
    supplier_id: int,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.SupplierPublicKey]:
    require_visible_supplier(session, user, supplier_id)
    statement = select(tables.SupplierPublicKey).where(
        tables.SupplierPublicKey.supplier_id == supplier_id
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(
            tables.SupplierPublicKey.created_at.desc(),
            tables.SupplierPublicKey.id.desc(),
        ),
    )
    now = datetime.now(UTC)
    return page([_out(row, now) for row in rows], total, limit=limit, offset=offset)


def create_supplier_public_key(
    session: Session,
    user: tables.User,
    supplier_id: int,
    payload: object,
) -> schemas.SupplierPublicKey:
    require_visible_supplier(session, user, supplier_id)
    reject_secret_material(session, user, supplier_id, payload, False)
    armored, replaces_id = _fields(payload)
    parsed = _parse(armored)
    reject_secret_material(session, user, supplier_id, armored, parsed.secret)
    if parsed.fingerprint is None or parsed.algorithm is None:
        raise _unreadable() from None
    if replaces_id is not None and not _same_supplier(session, supplier_id, replaces_id):
        raise NotFoundError("Supplier public key not found")
    fingerprint = parsed.fingerprint
    algorithm = parsed.algorithm
    failure: str | None = None
    built: schemas.SupplierPublicKey | None = None
    with write_transaction(session):
        locked_ids = _lock_create_ids(session, supplier_id, fingerprint)
        now = datetime.now(UTC)
        if (
            replaces_id is not None
            and _active_same_supplier(session, supplier_id, replaces_id) is None
        ):
            raise NotFoundError("Supplier public key not found")
        _release_lapsed_ids(session, locked_ids, now)
        if _fingerprint_held(session, fingerprint):
            session.add(
                _audit(
                    now=now,
                    user_id=user.id,
                    supplier_id=supplier_id,
                    action="reject",
                    outcome="failure",
                    failure_class="fingerprint_taken",
                    fingerprint=fingerprint,
                    object_id=None,
                )
            )
            failure = "fingerprint_taken"
        else:
            row = tables.SupplierPublicKey(
                supplier_id=supplier_id,
                armored_public_key=armored,
                fingerprint=fingerprint,
                key_expires_at=parsed.expires,
                algorithm=algorithm,
                status="pending",
                created_by=user.id,
                created_at=now,
                pending_expires_at=now + timedelta(days=_PENDING_DAYS),
                replaces_id=replaces_id,
            )
            try:
                with session.begin_nested():
                    session.add(row)
                    session.flush()
            except IntegrityError as exc:
                _drop_pending(session, row)
                if _constraint_name(exc) != _FINGERPRINT_HELD:
                    raise
                session.add(
                    _audit(
                        now=now,
                        user_id=user.id,
                        supplier_id=supplier_id,
                        action="reject",
                        outcome="failure",
                        failure_class="fingerprint_taken",
                        fingerprint=fingerprint,
                        object_id=None,
                    )
                )
                failure = "fingerprint_taken"
            else:
                session.add(
                    _audit(
                        now=now,
                        user_id=user.id,
                        supplier_id=supplier_id,
                        action="replace" if replaces_id is not None else "upload",
                        outcome="success",
                        failure_class=None,
                        fingerprint=fingerprint,
                        object_id=row.id,
                    )
                )
                built = _out(row, now)
    if failure == "fingerprint_taken":
        raise _taken() from None
    if built is None:
        raise _unreadable() from None
    return built


def confirm_supplier_public_key(
    session: Session,
    user: tables.User,
    supplier_id: int,
    key_id: int,
) -> schemas.SupplierPublicKey:
    require_visible_supplier(session, user, supplier_id)
    if user.role == "satellite":
        raise ForbiddenError("Confirmation is limited to core")
    failure: str | None = None
    built: schemas.SupplierPublicKey | None = None
    with write_transaction(session):
        session.execute(text(_LOCK_KEYS), {"supplier_id": supplier_id})
        row = session.scalar(
            select(tables.SupplierPublicKey)
            .where(
                tables.SupplierPublicKey.id == key_id,
                tables.SupplierPublicKey.supplier_id == supplier_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None:
            raise NotFoundError("Supplier public key not found")
        now = datetime.now(UTC)
        fingerprint = row.fingerprint
        object_id = row.id
        if not _confirmable(row, now):
            session.add(
                _audit(
                    now=now,
                    user_id=user.id,
                    supplier_id=supplier_id,
                    action="confirm",
                    outcome="failure",
                    failure_class="not_confirmable",
                    fingerprint=fingerprint,
                    object_id=object_id,
                )
            )
            failure = "not_confirmable"
        else:
            try:
                with session.begin_nested():
                    others = session.scalars(
                        select(tables.SupplierPublicKey)
                        .where(
                            tables.SupplierPublicKey.supplier_id == supplier_id,
                            tables.SupplierPublicKey.status == "active",
                            tables.SupplierPublicKey.id != row.id,
                        )
                        .execution_options(populate_existing=True)
                    ).all()
                    for other in others:
                        other.status = "retired"
                    session.flush()
                    row.status = "active"
                    row.confirmed_at = now
                    row.confirmed_by = user.id
                    session.flush()
            except IntegrityError as exc:
                if _constraint_name(exc) != _ONE_ACTIVE:
                    raise
                session.expire_all()
                session.add(
                    _audit(
                        now=now,
                        user_id=user.id,
                        supplier_id=supplier_id,
                        action="confirm",
                        outcome="failure",
                        failure_class="active_conflict",
                        fingerprint=fingerprint,
                        object_id=object_id,
                    )
                )
                failure = "active_conflict"
            else:
                session.add(
                    _audit(
                        now=now,
                        user_id=user.id,
                        supplier_id=supplier_id,
                        action="confirm",
                        outcome="success",
                        failure_class=None,
                        fingerprint=fingerprint,
                        object_id=object_id,
                    )
                )
                built = _out(row, now)
    if failure == "not_confirmable":
        raise DomainError(422, "invalid_public_key", "The key cannot be confirmed") from None
    if failure == "active_conflict":
        raise ConflictError("active_conflict", "One active key is allowed") from None
    if built is None:
        raise DomainError(422, "invalid_public_key", "The key cannot be confirmed") from None
    return built


def revoke_supplier_public_key(
    session: Session,
    user: tables.User,
    supplier_id: int,
    key_id: int,
) -> schemas.SupplierPublicKey:
    require_visible_supplier(session, user, supplier_id)
    failure: str | None = None
    built: schemas.SupplierPublicKey | None = None
    with write_transaction(session):
        row = session.scalar(
            select(tables.SupplierPublicKey)
            .where(
                tables.SupplierPublicKey.id == key_id,
                tables.SupplierPublicKey.supplier_id == supplier_id,
            )
            .with_for_update()
        )
        if row is None:
            raise NotFoundError("Supplier public key not found")
        now = datetime.now(UTC)
        if row.status == "revoked":
            session.add(
                _audit(
                    now=now,
                    user_id=user.id,
                    supplier_id=supplier_id,
                    action="revoke",
                    outcome="failure",
                    failure_class="already_revoked",
                    fingerprint=row.fingerprint,
                    object_id=row.id,
                )
            )
            failure = "already_revoked"
        else:
            row.status = "revoked"
            row.revoked_at = now
            session.flush()
            session.add(
                _audit(
                    now=now,
                    user_id=user.id,
                    supplier_id=supplier_id,
                    action="revoke",
                    outcome="success",
                    failure_class=None,
                    fingerprint=row.fingerprint,
                    object_id=row.id,
                )
            )
            built = _out(row, now)
    if failure == "already_revoked":
        raise ConflictError("already_revoked", "The key is already revoked") from None
    if built is None:
        raise NotFoundError("Supplier public key not found")
    return built


def _fields(payload: object) -> tuple[str, int | None]:
    if not isinstance(payload, dict) or "armored_public_key" not in payload:
        raise _required() from None
    armored = payload["armored_public_key"]
    if not isinstance(armored, str) or armored == "":
        raise _required() from None
    if "replaces_id" in payload and not _json_int(payload["replaces_id"]):
        raise _invalid() from None
    replaces_id = payload.get("replaces_id")
    if replaces_id is None:
        return armored, None
    if not _json_int(replaces_id):
        raise _invalid() from None
    return armored, replaces_id


def _parse(armored: str) -> _Parsed:
    try:
        data = armored.encode("utf-8")
    except UnicodeEncodeError:
        raise _unreadable() from None
    cert, secret = _open_cert(data)
    if cert is not None and secret:
        return _Parsed(True, None, None, None)
    count = _certificate_count(data)
    if count != 1:
        raise _one_key() from None
    if cert is None:
        raise _unreadable() from None
    fingerprint = cert.fingerprint.lower()
    if _FINGERPRINT.fullmatch(fingerprint) is None:
        raise _unreadable() from None
    expires = _expiry(cert)
    if expires is not None and expires <= datetime.now(UTC):
        raise _expired() from None
    if cert.is_revoked:
        raise _revoked_cert() from None
    algorithm = _algorithm(data)
    if algorithm is None or len(algorithm) > 64:
        raise _unreadable() from None
    return _Parsed(False, fingerprint, expires, algorithm)


def _open_cert(data: bytes) -> tuple[Cert | None, bool]:
    try:
        cert = Cert.from_bytes(data)
    except RuntimeError:
        return None, False
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        secret = bool(cert.has_secret_keys)
    return cert, secret


def _certificate_count(data: bytes) -> int:
    try:
        return len(Cert.split_bytes(data))
    except RuntimeError:
        raise _unreadable() from None


def _expiry(cert: Cert) -> datetime | None:
    expires = cert.expiration
    if expires is None:
        return None
    if expires.tzinfo is None:
        return expires.replace(tzinfo=UTC)
    return expires.astimezone(UTC)


def _algorithm(data: bytes) -> str | None:
    try:
        pile = PacketPile.from_bytes(data)
    except RuntimeError:
        return None
    for packet in pile:
        if packet.tag != Tag.PublicKey:
            continue
        algo = packet.key_algorithm
        if algo is None:
            return None
        return str(algo)
    return None


def _same_supplier(session: Session, supplier_id: int, key_id: int) -> bool:
    owner = session.scalar(
        select(tables.SupplierPublicKey.supplier_id).where(tables.SupplierPublicKey.id == key_id)
    )
    return owner == supplier_id


def _lock_create_ids(session: Session, supplier_id: int, fingerprint: str) -> list[int]:
    return list(
        session.scalars(
            select(tables.SupplierPublicKey.id)
            .where(
                or_(
                    tables.SupplierPublicKey.supplier_id == supplier_id,
                    tables.SupplierPublicKey.fingerprint == fingerprint,
                )
            )
            .order_by(tables.SupplierPublicKey.id)
            .with_for_update()
        ).all()
    )


def _active_same_supplier(
    session: Session, supplier_id: int, key_id: int
) -> tables.SupplierPublicKey | None:
    row = session.scalar(
        select(tables.SupplierPublicKey)
        .where(
            tables.SupplierPublicKey.id == key_id,
            tables.SupplierPublicKey.supplier_id == supplier_id,
        )
        .execution_options(populate_existing=True)
    )
    if row is None or row.status != "active":
        return None
    return row


def _release_lapsed_ids(session: Session, ids: list[int], now: datetime) -> None:
    if not ids:
        return
    session.execute(
        update(tables.SupplierPublicKey)
        .where(
            tables.SupplierPublicKey.id.in_(ids),
            tables.SupplierPublicKey.status == "pending",
            tables.SupplierPublicKey.confirmed_at.is_(None),
            tables.SupplierPublicKey.pending_expires_at.is_not(None),
            tables.SupplierPublicKey.pending_expires_at <= now,
        )
        .values(pending_expires_at=None)
    )


def _fingerprint_held(session: Session, fingerprint: str) -> bool:
    found = session.scalar(
        select(tables.SupplierPublicKey.id)
        .where(
            tables.SupplierPublicKey.fingerprint == fingerprint,
            or_(
                tables.SupplierPublicKey.confirmed_at.is_not(None),
                and_(
                    tables.SupplierPublicKey.status == "pending",
                    tables.SupplierPublicKey.revoked_at.is_(None),
                    tables.SupplierPublicKey.pending_expires_at.is_not(None),
                ),
            ),
        )
        .limit(1)
    )
    return found is not None


def _confirmable(row: tables.SupplierPublicKey, now: datetime) -> bool:
    if row.status != "pending" or row.revoked_at is not None:
        return False
    if row.pending_expires_at is None or row.pending_expires_at <= now:
        return False
    return row.key_expires_at is None or row.key_expires_at > now


def _audit(
    *,
    now: datetime,
    user_id: int,
    supplier_id: int,
    action: str,
    outcome: str,
    failure_class: str | None,
    fingerprint: str | None,
    object_id: int | None,
) -> tables.OpenPgpAudit:
    return tables.OpenPgpAudit(
        created_at=now,
        actor_user_id=user_id,
        supplier_id=supplier_id,
        action=action,
        outcome=outcome,
        failure_class=failure_class,
        fingerprint=fingerprint,
        object_kind=_OBJECT_KIND,
        object_id=object_id,
    )


def _out(row: tables.SupplierPublicKey, now: datetime) -> schemas.SupplierPublicKey:
    usage, valid = _usage(row.status, row.key_expires_at, now)
    return schemas.SupplierPublicKey(
        id=row.id,
        supplier_id=row.supplier_id,
        fingerprint=row.fingerprint,
        key_expires_at=row.key_expires_at,
        algorithm=row.algorithm,
        status=schemas.PublicKeyStatus(row.status),
        usage=schemas.PublicKeyUsage(usage),
        currently_valid=valid,
        created_at=row.created_at,
        confirmed_at=row.confirmed_at,
        revoked_at=row.revoked_at,
        replaces_id=row.replaces_id,
        pending_expires_at=row.pending_expires_at,
    )


def _usage(status: str, expires: datetime | None, now: datetime) -> tuple[str, bool]:
    if expires is not None and expires <= now:
        return "none", False
    if status == "active":
        return "encrypt_and_verify", True
    if status == "retired":
        return "verify_only", True
    return "none", False


def _drop_pending(session: Session, row: tables.SupplierPublicKey) -> None:
    if object_session(row) is session:
        session.expunge(row)


def _constraint_name(exc: IntegrityError) -> str:
    origin = exc.orig
    diag = getattr(origin, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return name if isinstance(name, str) else ""


def _json_int(value: object) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and _BIGINT_MIN <= value <= _BIGINT_MAX
    )


def _required() -> DomainError:
    return DomainError(422, "invalid_public_key", "A public key is required")


def _invalid() -> DomainError:
    return DomainError(422, "invalid_public_key", "The request is invalid")


def _unreadable() -> DomainError:
    return DomainError(422, "invalid_public_key", "The public key could not be read")


def _one_key() -> DomainError:
    return DomainError(422, "invalid_public_key", "One public key is required")


def _expired() -> DomainError:
    return DomainError(422, "invalid_public_key", "The public key is expired")


def _revoked_cert() -> DomainError:
    return DomainError(422, "invalid_public_key", "The public key is revoked")


def _taken() -> ConflictError:
    return ConflictError("fingerprint_taken", "This fingerprint is already registered")
