"""Custom exceptions for Smart Backlog Assistant V2."""


class SmartBacklogError(Exception):
    """Base exception for Smart Backlog Assistant errors."""
    
    def __init__(self, message: str, error_code: str = None, details: dict = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}


class WorkflowError(SmartBacklogError):
    """Exception raised during workflow execution."""
    pass


class AgentError(SmartBacklogError):
    """Exception raised by AI agents."""
    pass


class StorageError(SmartBacklogError):
    """Exception raised during data storage operations."""
    pass


class RAGError(SmartBacklogError):
    """Exception raised during RAG operations."""
    pass


class SessionError(SmartBacklogError):
    """Exception raised during session management."""
    pass


class ValidationError(SmartBacklogError):
    """Exception raised during data validation."""
    pass


class ConfigurationError(SmartBacklogError):
    """Exception raised due to configuration issues."""
    pass


class AuthenticationError(SmartBacklogError):
    """Exception raised during authentication."""
    pass


class RateLimitError(SmartBacklogError):
    """Exception raised when rate limits are exceeded."""
    pass
