from app.models import tables


def is_satellite(user: tables.User) -> bool:
    return user.role == "satellite"


def scoped_supplier_id(user: tables.User) -> int | None:
    if not is_satellite(user):
        return None
    return user.supplier_id
