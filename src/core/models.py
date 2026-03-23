"""Core domain models for Smart Backlog Assistant V2."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class Priority(str, Enum):
    """Priority levels for backlog items."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Status(str, Enum):
    """Status values for backlog items."""
    BACKLOG = "backlog"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    BLOCKED = "blocked"


class Category(str, Enum):
    """Category types for backlog items."""
    FEATURE = "feature"
    BUG = "bug"
    TECHNICAL_DEBT = "technical_debt"
    RESEARCH = "research"
    DOCUMENTATION = "documentation"


class EntityType(str, Enum):
    """Types of entities that can be extracted."""
    PERSON = "person"
    PROJECT = "project"
    REQUIREMENT = "requirement"
    DECISION = "decision"
    TECHNOLOGY = "technology"
    DEADLINE = "deadline"
    RISK = "risk"


class Document(BaseModel):
    """Represents a document to be processed."""
    id: UUID = Field(default_factory=uuid4)
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)
    file_type: str = Field(..., description="File extension or MIME type")
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class BacklogItem(BaseModel):
    """Represents a backlog item."""
    id: UUID = Field(default_factory=uuid4)
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    priority: Priority = Field(default=Priority.MEDIUM)
    status: Status = Field(default=Status.BACKLOG)
    category: Category = Field(default=Category.FEATURE)
    story_points: Optional[int] = Field(None, ge=1, le=100)
    business_value: Optional[int] = Field(None, ge=1, le=100)
    technical_complexity: Optional[int] = Field(None, ge=1, le=100)
    tags: List[str] = Field(default_factory=list)
    assignee: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class UserStory(BaseModel):
    """Represents a user story."""
    id: UUID = Field(default_factory=uuid4)
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    user_persona: str = Field(..., description="Who is the user")
    user_goal: str = Field(..., description="What does the user want")
    user_benefit: str = Field(..., description="Why does the user want it")
    acceptance_criteria: List[str] = Field(default_factory=list)
    priority: Priority = Field(default=Priority.MEDIUM)
    story_points: Optional[int] = Field(None, ge=1, le=100)
    tags: List[str] = Field(default_factory=list)
    backlog_item_id: Optional[UUID] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Entity(BaseModel):
    """Represents an extracted entity from conversations."""
    id: UUID = Field(default_factory=uuid4)
    name: str = Field(..., min_length=1, max_length=200)
    type: EntityType
    value: Union[str, int, float, bool, Dict[str, Any]]
    confidence: float = Field(..., ge=0.0, le=1.0)
    context: str = Field(..., description="Context where entity was mentioned")
    first_mentioned: datetime = Field(default_factory=datetime.utcnow)
    last_mentioned: datetime = Field(default_factory=datetime.utcnow)
    session_id: UUID


class ActionItem(BaseModel):
    """Represents an action item from conversations."""
    id: UUID = Field(default_factory=uuid4)
    description: str = Field(..., min_length=1)
    assignee: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: Priority = Field(default=Priority.MEDIUM)
    status: Status = Field(default=Status.BACKLOG)
    context: str = Field(..., description="Context where action item was identified")
    session_id: UUID
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Session(BaseModel):
    """Represents a user session with context continuity."""
    id: UUID = Field(default_factory=uuid4)
    user_id: Optional[str] = None
    operation_type: str = Field(..., description="Type of operation being performed")
    context_summary: str = Field(default="", description="Summary of session context")
    entities: List[Entity] = Field(default_factory=list)
    action_items: List[ActionItem] = Field(default_factory=list)
    decisions_made: List[Dict[str, Any]] = Field(default_factory=list)
    conversation_history: List[Dict[str, str]] = Field(default_factory=list)
    is_continuation: bool = Field(default=False)
    parent_session_id: Optional[UUID] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    finalized_at: Optional[datetime] = None


class WorkflowState(BaseModel):
    """Represents the state of a LangGraph workflow."""
    session_id: UUID
    user_id: Optional[str] = None
    operation_type: str
    
    # Input data
    document: Optional[Document] = None
    backlog_items: List[BacklogItem] = Field(default_factory=list)
    
    # Processing state
    current_step: str = "start"
    completed_steps: List[str] = Field(default_factory=list)
    failed_steps: List[str] = Field(default_factory=list)
    retry_count: int = 0
    
    # Results
    extracted_requirements: List[str] = Field(default_factory=list)
    generated_stories: List[UserStory] = Field(default_factory=list)
    priority_assessments: List[Dict[str, Any]] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    
    # Session context
    previous_sessions: List[Dict[str, Any]] = Field(default_factory=list)
    active_entities: Dict[str, Entity] = Field(default_factory=dict)
    open_action_items: List[ActionItem] = Field(default_factory=list)
    
    # Error handling
    last_error: Optional[str] = None
    requires_human_approval: bool = False
    approval_status: Optional[str] = None
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class RAGQuery(BaseModel):
    """Represents a RAG query for knowledge retrieval."""
    id: UUID = Field(default_factory=uuid4)
    query_text: str = Field(..., min_length=1)
    session_id: UUID
    operation_type: str
    metadata_filters: Dict[str, Any] = Field(default_factory=dict)
    max_results: int = Field(default=20, ge=1, le=100)
    confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class RAGResult(BaseModel):
    """Represents results from RAG retrieval."""
    query_id: UUID
    documents: List[Dict[str, Any]] = Field(default_factory=list)
    reranked_documents: List[Dict[str, Any]] = Field(default_factory=list)
    confidence_scores: List[float] = Field(default_factory=list)
    citations: List[str] = Field(default_factory=list)
    retrieval_time_ms: float
    reranking_time_ms: float
    total_time_ms: float
