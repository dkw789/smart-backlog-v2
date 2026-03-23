"""Core domain models and interfaces for Smart Backlog Assistant V2."""

from .models import (
    Document,
    BacklogItem,
    UserStory,
    Session,
    Entity,
    ActionItem,
    WorkflowState,
    Priority,
    Status,
    Category,
)

from .interfaces import (
    AgentInterface,
    WorkflowInterface,
    StorageInterface,
    RAGInterface,
)

from .exceptions import (
    SmartBacklogError,
    WorkflowError,
    AgentError,
    StorageError,
    RAGError,
)

__all__ = [
    # Models
    "Document",
    "BacklogItem", 
    "UserStory",
    "Session",
    "Entity",
    "ActionItem",
    "WorkflowState",
    "Priority",
    "Status",
    "Category",
    # Interfaces
    "AgentInterface",
    "WorkflowInterface", 
    "StorageInterface",
    "RAGInterface",
    # Exceptions
    "SmartBacklogError",
    "WorkflowError",
    "AgentError",
    "StorageError",
    "RAGError",
]
