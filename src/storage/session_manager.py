"""Session management for Smart Backlog Assistant V2."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from ..core.interfaces import SessionManagerInterface, StorageInterface
from ..core.models import Session, Entity, ActionItem
from ..core.exceptions import SessionError


class SessionManager(SessionManagerInterface):
    """Session management implementation."""

    def __init__(self, storage: StorageInterface):
        self.storage = storage

    async def start_session(
        self, 
        user_id: Optional[str], 
        operation_type: str,
        continue_previous: bool = True
    ) -> Session:
        """Start a new session or continue previous one."""
        try:
            session_id = uuid4()
            parent_session_id = None
            is_continuation = False

            # If continuing and user_id provided, find most recent session
            if continue_previous and user_id:
                recent_sessions = await self.storage.get_recent_sessions(user_id, limit=1)
                if recent_sessions:
                    parent_session_id = recent_sessions[0].id
                    is_continuation = True

            # Create new session
            session = Session(
                id=session_id,
                user_id=user_id,
                operation_type=operation_type,
                is_continuation=is_continuation,
                parent_session_id=parent_session_id,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )

            await self.storage.save_session(session)
            return session

        except Exception as e:
            raise SessionError(f"Failed to start session: {str(e)}")

    async def finalize_session(self, session_id: UUID) -> None:
        """Finalize session and extract entities/action items."""
        try:
            session = await self.storage.get_session(session_id)
            if not session:
                raise SessionError(f"Session {session_id} not found")

            # Mark session as finalized
            session.finalized_at = datetime.utcnow()
            session.updated_at = datetime.utcnow()
            
            await self.storage.save_session(session)

        except Exception as e:
            raise SessionError(f"Failed to finalize session: {str(e)}")

    async def get_session_context(self, user_id: str, operation_type: str) -> Dict[str, Any]:
        """Get context for session continuation."""
        try:
            # Get recent sessions
            recent_sessions = await self.storage.get_recent_sessions(user_id, limit=5)
            
            # Get active entities
            entities = await self.storage.get_entities_for_user(user_id, limit=50)
            
            # Get open action items
            action_items = await self.storage.get_open_action_items(user_id)

            # Create context summary
            context_summary = ""
            if recent_sessions:
                context_summary = f"Previous {len(recent_sessions)} sessions. "
            if entities:
                context_summary += f"{len(entities)} active entities. "
            if action_items:
                context_summary += f"{len(action_items)} open action items."

            return {
                "recent_sessions": [
                    {
                        "id": str(session.id),
                        "operation_type": session.operation_type,
                        "context_summary": session.context_summary,
                        "created_at": session.created_at.isoformat()
                    }
                    for session in recent_sessions
                ],
                "active_entities": [
                    {
                        "name": entity.name,
                        "type": entity.type.value,
                        "confidence": entity.confidence,
                        "last_mentioned": entity.last_mentioned.isoformat()
                    }
                    for entity in entities
                ],
                "open_action_items": [
                    {
                        "id": str(item.id),
                        "description": item.description,
                        "priority": item.priority.value,
                        "created_at": item.created_at.isoformat()
                    }
                    for item in action_items
                ],
                "context_summary": context_summary.strip()
            }

        except Exception as e:
            raise SessionError(f"Failed to get session context: {str(e)}")

    async def remember_explicitly(self, session_id: UUID, item: str, item_type: str) -> None:
        """Explicitly remember an item as requested by user."""
        try:
            # Create entity for explicitly remembered item
            entity = Entity(
                name=f"explicit_{item_type}",
                type="decision",  # Treat explicit memories as decisions
                value=item,
                confidence=1.0,  # Explicit memories have full confidence
                context=f"Explicitly remembered by user: {item}",
                session_id=session_id
            )
            
            await self.storage.save_entity(entity)

        except Exception as e:
            raise SessionError(f"Failed to remember item explicitly: {str(e)}")

    async def forget_explicitly(self, session_id: UUID, pattern: str) -> List[str]:
        """Forget items matching pattern as requested by user."""
        try:
            # For MVP, we'll implement simple pattern matching
            # In Phase 3, this could use more sophisticated matching
            
            session = await self.storage.get_session(session_id)
            if not session or not session.user_id:
                return []

            # Get user's entities
            entities = await self.storage.get_entities_for_user(session.user_id)
            
            # Find entities matching pattern (simple substring match for MVP)
            forgotten_items = []
            for entity in entities:
                if pattern.lower() in entity.name.lower() or pattern.lower() in str(entity.value).lower():
                    forgotten_items.append(f"{entity.name}: {entity.value}")
                    # In a full implementation, we'd mark entities as forgotten
                    # For MVP, we just return what would be forgotten

            return forgotten_items

        except Exception as e:
            raise SessionError(f"Failed to forget items: {str(e)}")

    async def get_session_status(self, session_id: UUID) -> Dict[str, Any]:
        """Get current session status."""
        try:
            session = await self.storage.get_session(session_id)
            if not session:
                raise SessionError(f"Session {session_id} not found")

            # Get session statistics
            entities = []
            action_items = []
            
            if session.user_id:
                entities = await self.storage.get_entities_for_user(session.user_id)
                action_items = await self.storage.get_open_action_items(session.user_id)

            return {
                "session_id": str(session.id),
                "user_id": session.user_id,
                "operation_type": session.operation_type,
                "is_continuation": session.is_continuation,
                "context_summary": session.context_summary,
                "created_at": session.created_at.isoformat(),
                "updated_at": session.updated_at.isoformat(),
                "finalized_at": session.finalized_at.isoformat() if session.finalized_at else None,
                "statistics": {
                    "active_entities": len(entities),
                    "open_action_items": len(action_items),
                    "is_finalized": session.finalized_at is not None
                }
            }

        except Exception as e:
            raise SessionError(f"Failed to get session status: {str(e)}")
