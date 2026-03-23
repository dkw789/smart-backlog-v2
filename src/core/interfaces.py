"""Abstract interfaces for Smart Backlog Assistant V2 components."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from uuid import UUID

from .models import (
    Document,
    BacklogItem,
    UserStory,
    Session,
    Entity,
    ActionItem,
    WorkflowState,
    RAGQuery,
    RAGResult,
)


class AgentInterface(ABC):
    """Abstract interface for AI agents."""

    @abstractmethod
    async def process(self, input_data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Process input data and return results."""
        pass

    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """Return list of agent capabilities."""
        pass


class WorkflowInterface(ABC):
    """Abstract interface for LangGraph workflows."""

    @abstractmethod
    async def execute(self, initial_state: WorkflowState) -> WorkflowState:
        """Execute the workflow and return final state."""
        pass

    @abstractmethod
    def get_workflow_definition(self) -> Dict[str, Any]:
        """Return workflow definition for inspection."""
        pass

    @abstractmethod
    async def resume(self, state: WorkflowState, from_step: str) -> WorkflowState:
        """Resume workflow from a specific step."""
        pass


class StorageInterface(ABC):
    """Abstract interface for data storage."""

    @abstractmethod
    async def save_session(self, session: Session) -> None:
        """Save session data."""
        pass

    @abstractmethod
    async def get_session(self, session_id: UUID) -> Optional[Session]:
        """Retrieve session by ID."""
        pass

    @abstractmethod
    async def save_entity(self, entity: Entity) -> None:
        """Save extracted entity."""
        pass

    @abstractmethod
    async def get_entities_for_user(self, user_id: str, limit: int = 100) -> List[Entity]:
        """Get entities for a specific user."""
        pass

    @abstractmethod
    async def save_action_item(self, action_item: ActionItem) -> None:
        """Save action item."""
        pass

    @abstractmethod
    async def get_open_action_items(self, user_id: str) -> List[ActionItem]:
        """Get open action items for a user."""
        pass

    @abstractmethod
    async def save_document(self, document: Document) -> None:
        """Save document."""
        pass

    @abstractmethod
    async def get_document(self, document_id: UUID) -> Optional[Document]:
        """Retrieve document by ID."""
        pass


class RAGInterface(ABC):
    """Abstract interface for RAG (Retrieval-Augmented Generation) system."""

    @abstractmethod
    async def index_document(self, document: Document, metadata: Dict[str, Any]) -> None:
        """Index a document for retrieval."""
        pass

    @abstractmethod
    async def query(self, rag_query: RAGQuery) -> RAGResult:
        """Perform RAG query and return results."""
        pass

    @abstractmethod
    async def rerank_documents(
        self, 
        query: str, 
        documents: List[Dict[str, Any]], 
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """Rerank documents based on query relevance."""
        pass

    @abstractmethod
    async def get_similar_documents(
        self, 
        query: str, 
        metadata_filters: Dict[str, Any], 
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Get similar documents based on semantic similarity."""
        pass

    @abstractmethod
    async def delete_document(self, document_id: UUID) -> None:
        """Remove document from index."""
        pass


class CacheInterface(ABC):
    """Abstract interface for caching system."""

    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        pass

    @abstractmethod
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set value in cache with optional TTL."""
        pass

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete key from cache."""
        pass

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check if key exists in cache."""
        pass

    @abstractmethod
    async def clear(self) -> None:
        """Clear all cache entries."""
        pass


class SessionManagerInterface(ABC):
    """Abstract interface for session management."""

    @abstractmethod
    async def start_session(
        self, 
        user_id: Optional[str], 
        operation_type: str,
        continue_previous: bool = True
    ) -> Session:
        """Start a new session or continue previous one."""
        pass

    @abstractmethod
    async def finalize_session(self, session_id: UUID) -> None:
        """Finalize session and extract entities/action items."""
        pass

    @abstractmethod
    async def get_session_context(self, user_id: str, operation_type: str) -> Dict[str, Any]:
        """Get context for session continuation."""
        pass

    @abstractmethod
    async def remember_explicitly(self, session_id: UUID, item: str, item_type: str) -> None:
        """Explicitly remember an item as requested by user."""
        pass

    @abstractmethod
    async def forget_explicitly(self, session_id: UUID, pattern: str) -> List[str]:
        """Forget items matching pattern as requested by user."""
        pass
