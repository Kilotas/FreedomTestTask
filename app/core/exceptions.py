from http import HTTPStatus


class AppException(Exception):
    status_code: int = HTTPStatus.INTERNAL_SERVER_ERROR
    detail: str = "Internal server error"

    def __init__(self, detail: str | None = None):
        self.detail = detail or self.__class__.detail
        super().__init__(self.detail)


class EmailAlreadyExistsError(AppException):
    status_code = HTTPStatus.CONFLICT
    detail = "User with this email already exists"


class InvalidCredentialsError(AppException):
    status_code = HTTPStatus.UNAUTHORIZED
    detail = "Invalid email or password"


class UserNotFoundError(AppException):
    status_code = HTTPStatus.NOT_FOUND
    detail = "User not found"


class UserInactiveError(AppException):
    status_code = HTTPStatus.FORBIDDEN
    detail = "User account is inactive"


class TokenExpiredError(AppException):
    status_code = HTTPStatus.UNAUTHORIZED
    detail = "Token has expired"


class TokenInvalidError(AppException):
    status_code = HTTPStatus.UNAUTHORIZED
    detail = "Token is invalid"


class NoteNotFoundError(AppException):
    status_code = HTTPStatus.NOT_FOUND
    detail = "Note not found"


class NoteAccessDeniedError(AppException):
    status_code = HTTPStatus.FORBIDDEN
    detail = "Access to this note is denied"


class ServiceUnavailableError(AppException):
    status_code = HTTPStatus.SERVICE_UNAVAILABLE
    detail = "Service temporarily unavailable, please try again later"
