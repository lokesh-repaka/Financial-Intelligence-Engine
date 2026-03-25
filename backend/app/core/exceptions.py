class BaseAppException(Exception):
    """Base exception for all application errors."""
    def __init__(self, message: str, details: dict = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}

class LLMError(BaseAppException):
    """Raised when LLM calls fail."""
    pass

class ValidationError(BaseAppException):
    """Raised when data validation fails."""
    pass

class NotFoundError(BaseAppException):
    """Raised when a resource is not found."""
    pass

class ProcessingError(BaseAppException):
    """Raised during general processing failures."""
    pass

class AuthError(BaseAppException):
    """Raised when authentication fails."""
    pass
