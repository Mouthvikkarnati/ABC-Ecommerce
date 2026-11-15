"""Application-level exceptions mapped to API responses."""


class AppException(Exception):
    """Base exception carrying a response message and HTTP status."""

    def __init__(self, message: str, status_code: int = 400):
        """Initialize the response message and status code."""
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NotFoundException(AppException):
    """Exception for resources that could not be found."""

    def __init__(self, message: str = "Resource not found"):
        """Initialize a not-found exception."""
        super().__init__(message, status_code=404)


class BadRequestException(AppException):
    """Exception for invalid client requests."""

    def __init__(self, message: str = "Bad request"):
        """Initialize a bad-request exception."""
        super().__init__(message, status_code=400)


class ConflictException(AppException):
    """Exception for requests conflicting with current resource state."""

    def __init__(self, message: str = "Conflict"):
        """Initialize a conflict exception."""
        super().__init__(message, status_code=409)
