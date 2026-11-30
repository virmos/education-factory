class DomainError(Exception):
    def __init__(self, code: str, message: str, status: int = 422, fields: list | None = None):
        super().__init__(message)
        self.code, self.message, self.status, self.fields = code, message, status, fields or []


def require(condition: bool, code: str, message: str, status: int = 422, fields: list | None = None):
    if not condition:
        raise DomainError(code, message, status, fields)
