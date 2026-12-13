class DomainError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class NotFoundError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(404, "not_found", message)


class ConflictError(DomainError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(409, code, message)


class UnauthorizedError(DomainError):
    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(401, "not_authenticated", message)


class ForbiddenError(DomainError):
    def __init__(self, message: str = "Core role required") -> None:
        super().__init__(403, "forbidden", message)
