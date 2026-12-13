from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.params import Ids, Limit, Offset
from app.api.responses import ERROR_401, ERROR_403, ERROR_404
from app.auth import current_user
from app.db import get_session
from app.schemas import (
    CertificateStatus,
    Page,
    SupplierCertificate,
    SupplierCertificateCreate,
    SupplierCertificateUpdate,
)
from app.services import certificates

router = APIRouter(prefix="/supplier-certificates", tags=["supplier-certificates"])


@router.get(
    "",
    operation_id="list_supplier_certificates",
    response_model=Page[SupplierCertificate],
    responses=ERROR_401,
)
def list_supplier_certificates(
    user: Annotated[object, Depends(current_user)],
    supplier_id: Ids = None,
    status: Annotated[list[CertificateStatus] | None, Query()] = None,
    limit: Limit = 20,
    offset: Offset = 0,
    session: Session = Depends(get_session),
) -> Page[SupplierCertificate]:
    return certificates.list_supplier_certificates(
        session,
        user,
        supplier_id,
        status,
        limit,
        offset,
    )


@router.post(
    "",
    operation_id="create_supplier_certificate",
    response_model=SupplierCertificate,
    status_code=201,
    responses={**ERROR_401, **ERROR_403, **ERROR_404},
)
def create_supplier_certificate(
    payload: SupplierCertificateCreate,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> SupplierCertificate:
    return certificates.create_supplier_certificate(session, user, payload)


@router.patch(
    "/{certificate_id}",
    operation_id="update_supplier_certificate",
    response_model=SupplierCertificate,
    responses={**ERROR_401, **ERROR_403, **ERROR_404},
)
def update_supplier_certificate(
    certificate_id: int,
    payload: SupplierCertificateUpdate,
    user: Annotated[object, Depends(current_user)],
    session: Session = Depends(get_session),
) -> SupplierCertificate:
    return certificates.update_supplier_certificate(session, user, certificate_id, payload)
