class PajohnsException(Exception):
    """Base exception for the Papa John's SDK."""
    pass

class NetworkError(PajohnsException):
    """Raised when a network request fails (timeout, connection error, etc.)."""
    pass

class APIError(PajohnsException):
    """Raised when the API returns a non-200 status or a business logic error."""
    def __init__(self, message: str, status_code: int = None, error_code: str = None):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code

class AuthError(APIError):
    """Raised for authentication failures, expired tokens, or insufficient permissions."""
    pass

class ValidationError(PajohnsException):
    """Raised when client-side data validation fails or required fields are missing."""
    pass
