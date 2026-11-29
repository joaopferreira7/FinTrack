"""
Exceções de domínio da aplicação.

Hierarquia clara:
  AppException (base)
    ├── ValidationError   → 400
    ├── AuthError         → 401
    ├── ForbiddenError    → 403
    ├── NotFoundError     → 404
    ├── ConflictError     → 409
    └── ExternalServiceError → 502

Os handlers em create_app() convertem cada tipo no status HTTP correto,
sem precisar colocar lógica HTTP nas camadas de serviço.
"""
from http import HTTPStatus


class AppException(Exception):
    """Exceção base da aplicação."""
    status_code: int  = HTTPStatus.INTERNAL_SERVER_ERROR
    error_code: str   = "INTERNAL_ERROR"

    def __init__(self, message: str, error_code: str | None = None):
        super().__init__(message)
        self.message = message
        if error_code:
            self.error_code = error_code

    def to_dict(self) -> dict:
        return {"erro": self.message, "codigo": self.error_code}


class ValidationError(AppException):
    """Dados de entrada inválidos."""
    status_code = HTTPStatus.BAD_REQUEST
    error_code  = "VALIDATION_ERROR"


class AuthError(AppException):
    """Credenciais inválidas ou token ausente/expirado."""
    status_code = HTTPStatus.UNAUTHORIZED
    error_code  = "AUTH_ERROR"


class ForbiddenError(AppException):
    """Usuário autenticado mas sem permissão para o recurso."""
    status_code = HTTPStatus.FORBIDDEN
    error_code  = "FORBIDDEN"


class NotFoundError(AppException):
    """Recurso não encontrado."""
    status_code = HTTPStatus.NOT_FOUND
    error_code  = "NOT_FOUND"


class ConflictError(AppException):
    """Conflito — ex: email ou nome já cadastrado."""
    status_code = HTTPStatus.CONFLICT
    error_code  = "CONFLICT"


class ExternalServiceError(AppException):
    """Falha em serviço externo (ex: API do Groq)."""
    status_code = HTTPStatus.BAD_GATEWAY
    error_code  = "EXTERNAL_SERVICE_ERROR"
