from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app import schemas
from app.errors import DomainError, NotFoundError
from app.models import tables
from app.services.access import scoped_supplier_id
from app.services.filters import apply_filters, certificate_statuses, one_of
from app.services.pagination import page, paginate_scalars
from app.services.presenters import supplier_certificate_out, taipei_today
from app.services.transactions import write_transaction


def list_supplier_certificates(
    session: Session,
    user: tables.User,
    supplier_id: list[int] | None,
    status: list[schemas.CertificateStatus] | None,
    limit: int,
    offset: int,
) -> schemas.Page[schemas.SupplierCertificate]:
    statement = select(tables.SupplierCertificate).options(
        joinedload(tables.SupplierCertificate.supplier)
    )
    scope = scoped_supplier_id(user)
    if scope is not None:
        statement = statement.where(tables.SupplierCertificate.supplier_id == scope)
    statement = apply_filters(
        statement,
        [
            one_of(tables.SupplierCertificate.supplier_id, supplier_id),
            certificate_statuses(status, taipei_today()),
        ],
    )
    rows, total = paginate_scalars(
        session,
        statement,
        limit=limit,
        offset=offset,
        order_by=(tables.SupplierCertificate.expires_on, tables.SupplierCertificate.id),
    )
    return page(
        [supplier_certificate_out(row) for row in rows],
        total,
        limit=limit,
        offset=offset,
    )


def create_supplier_certificate(
    session: Session,
    user: tables.User,
    payload: schemas.SupplierCertificateCreate,
) -> schemas.SupplierCertificate:
    with write_transaction(session):
        scope = scoped_supplier_id(user)
        if scope is not None and scope != payload.supplier_id:
            raise NotFoundError("supplier not found")
        supplier = session.get(tables.Supplier, payload.supplier_id)
        if supplier is None:
            raise NotFoundError("supplier not found")
        _reject_dates(payload.issued_on, payload.expires_on)
        now = datetime.now(UTC)
        row = tables.SupplierCertificate(
            supplier=supplier,
            cert_type=payload.cert_type,
            identifier=payload.identifier,
            issued_on=payload.issued_on,
            expires_on=payload.expires_on,
            created_at=now,
            updated_at=now,
        )
        session.add(row)
        session.flush()
        return supplier_certificate_out(row)


def update_supplier_certificate(
    session: Session,
    user: tables.User,
    certificate_id: int,
    payload: schemas.SupplierCertificateUpdate,
) -> schemas.SupplierCertificate:
    with write_transaction(session):
        statement = (
            select(tables.SupplierCertificate)
            .where(tables.SupplierCertificate.id == certificate_id)
            .options(joinedload(tables.SupplierCertificate.supplier))
        )
        scope = scoped_supplier_id(user)
        if scope is not None:
            statement = statement.where(tables.SupplierCertificate.supplier_id == scope)
        row = session.scalar(
            statement.with_for_update(of=tables.SupplierCertificate).execution_options(
                populate_existing=True
            )
        )
        if row is None:
            raise NotFoundError("supplier certificate not found")
        changes = payload.model_dump(exclude_unset=True)
        issued_on = changes.get("issued_on", row.issued_on)
        expires_on = changes.get("expires_on", row.expires_on)
        _reject_dates(issued_on, expires_on)
        changed = False
        for key, value in changes.items():
            if getattr(row, key) != value:
                setattr(row, key, value)
                changed = True
        if changed:
            row.updated_at = datetime.now(UTC)
        session.flush()
        return supplier_certificate_out(row)


def _reject_dates(issued_on: date | None, expires_on: date | None) -> None:
    if expires_on is None or (issued_on is not None and issued_on > expires_on):
        raise _invalid_dates()


def _invalid_dates() -> DomainError:
    return DomainError(
        422,
        "invalid_certificate_dates",
        "issued_on must be less than or equal to expires_on",
    )
