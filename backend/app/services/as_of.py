from datetime import date

from app.errors import DomainError

_EARLIEST = date(1900, 1, 1)
_LATEST = date(2999, 12, 31)


def check_as_of(day: date) -> date:
    if day < _EARLIEST or day > _LATEST:
        raise DomainError(422, "invalid_as_of", "as_of is out of range")
    return day
