"""SQLite storage implementation for Smart Backlog Assistant V2."""

import sqlite3
import json
import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pathlib import Path

from ..core.interfaces import StorageInterface
from ..core.models import Document, Session, Entity, ActionItem
from ..core.exceptions import StorageError


class SQLiteStorage(StorageInterface):
    """SQLite-based storage implementation."""

    def __init__(self, db_path: str = "data/smart_backlog_v2.db"):
        self.db_path = db_path
        self._ensure_db_directory()
        self._init_database()

    def _ensure_db_directory(self):
        """Ensure database directory exists."""
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)

    def _init_database(self):
        """Initialize database tables."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    operation_type TEXT NOT NULL,
                    context_summary TEXT DEFAULT '',
                    is_continuation BOOLEAN DEFAULT FALSE,
                    parent_session_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    finalized_at TEXT,
                    FOREIGN KEY (parent_session_id) REFERENCES sessions (id)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS entities (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    value TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    context TEXT NOT NULL,
                    first_mentioned TEXT NOT NULL,
                    last_mentioned TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    user_id TEXT,
                    FOREIGN KEY (session_id) REFERENCES sessions (id)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS action_items (
                    id TEXT PRIMARY KEY,
                    description TEXT NOT NULL,
                    assignee TEXT,
                    due_date TEXT,
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL,
                    context TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    user_id TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions (id)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    metadata TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # Create indexes for performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_entities_user_id ON entities (user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_entities_session_id ON entities (session_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_action_items_user_id ON action_items (user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_action_items_status ON action_items (status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions (user_id)")

            conn.commit()

    async def save_session(self, session: Session) -> None:
        """Save session data."""
        try:
            def _save():
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute("""
                        INSERT OR REPLACE INTO sessions 
                        (id, user_id, operation_type, context_summary, is_continuation, 
                         parent_session_id, created_at, updated_at, finalized_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        str(session.id),
                        session.user_id,
                        session.operation_type,
                        session.context_summary,
                        session.is_continuation,
                        str(session.parent_session_id) if session.parent_session_id else None,
                        session.created_at.isoformat(),
                        session.updated_at.isoformat(),
                        session.finalized_at.isoformat() if session.finalized_at else None
                    ))
                    conn.commit()

            await asyncio.get_event_loop().run_in_executor(None, _save)

        except Exception as e:
            raise StorageError(f"Failed to save session: {str(e)}")

    async def get_session(self, session_id: UUID) -> Optional[Session]:
        """Retrieve session by ID."""
        try:
            def _get():
                with sqlite3.connect(self.db_path) as conn:
                    conn.row_factory = sqlite3.Row
                    cursor = conn.execute(
                        "SELECT * FROM sessions WHERE id = ?",
                        (str(session_id),)
                    )
                    row = cursor.fetchone()
                    return dict(row) if row else None

            row = await asyncio.get_event_loop().run_in_executor(None, _get)
            
            if not row:
                return None

            return Session(
                id=UUID(row["id"]),
                user_id=row["user_id"],
                operation_type=row["operation_type"],
                context_summary=row["context_summary"],
                is_continuation=bool(row["is_continuation"]),
                parent_session_id=UUID(row["parent_session_id"]) if row["parent_session_id"] else None,
                created_at=datetime.fromisoformat(row["created_at"]),
                updated_at=datetime.fromisoformat(row["updated_at"]),
                finalized_at=datetime.fromisoformat(row["finalized_at"]) if row["finalized_at"] else None
            )

        except Exception as e:
            raise StorageError(f"Failed to get session: {str(e)}")

    async def save_entity(self, entity: Entity) -> None:
        """Save extracted entity."""
        try:
            def _save():
                with sqlite3.connect(self.db_path) as conn:
                    # Get user_id from session
                    cursor = conn.execute(
                        "SELECT user_id FROM sessions WHERE id = ?",
                        (str(entity.session_id),)
                    )
                    session_row = cursor.fetchone()
                    user_id = session_row[0] if session_row else None

                    conn.execute("""
                        INSERT OR REPLACE INTO entities 
                        (id, name, type, value, confidence, context, first_mentioned, 
                         last_mentioned, session_id, user_id)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        str(entity.id),
                        entity.name,
                        entity.type.value,
                        json.dumps(entity.value),
                        entity.confidence,
                        entity.context,
                        entity.first_mentioned.isoformat(),
                        entity.last_mentioned.isoformat(),
                        str(entity.session_id),
                        user_id
                    ))
                    conn.commit()

            await asyncio.get_event_loop().run_in_executor(None, _save)

        except Exception as e:
            raise StorageError(f"Failed to save entity: {str(e)}")

    async def get_entities_for_user(self, user_id: str, limit: int = 100) -> List[Entity]:
        """Get entities for a specific user."""
        try:
            def _get():
                with sqlite3.connect(self.db_path) as conn:
                    conn.row_factory = sqlite3.Row
                    cursor = conn.execute("""
                        SELECT * FROM entities 
                        WHERE user_id = ? 
                        ORDER BY last_mentioned DESC 
                        LIMIT ?
                    """, (user_id, limit))
                    return [dict(row) for row in cursor.fetchall()]

            rows = await asyncio.get_event_loop().run_in_executor(None, _get)
            
            entities = []
            for row in rows:
                entity = Entity(
                    id=UUID(row["id"]),
                    name=row["name"],
                    type=row["type"],
                    value=json.loads(row["value"]),
                    confidence=row["confidence"],
                    context=row["context"],
                    first_mentioned=datetime.fromisoformat(row["first_mentioned"]),
                    last_mentioned=datetime.fromisoformat(row["last_mentioned"]),
                    session_id=UUID(row["session_id"])
                )
                entities.append(entity)
            
            return entities

        except Exception as e:
            raise StorageError(f"Failed to get entities for user: {str(e)}")

    async def save_action_item(self, action_item: ActionItem) -> None:
        """Save action item."""
        try:
            def _save():
                with sqlite3.connect(self.db_path) as conn:
                    # Get user_id from session
                    cursor = conn.execute(
                        "SELECT user_id FROM sessions WHERE id = ?",
                        (str(action_item.session_id),)
                    )
                    session_row = cursor.fetchone()
                    user_id = session_row[0] if session_row else None

                    conn.execute("""
                        INSERT OR REPLACE INTO action_items 
                        (id, description, assignee, due_date, priority, status, 
                         context, session_id, user_id, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        str(action_item.id),
                        action_item.description,
                        action_item.assignee,
                        action_item.due_date.isoformat() if action_item.due_date else None,
                        action_item.priority.value,
                        action_item.status.value,
                        action_item.context,
                        str(action_item.session_id),
                        user_id,
                        action_item.created_at.isoformat()
                    ))
                    conn.commit()

            await asyncio.get_event_loop().run_in_executor(None, _save)

        except Exception as e:
            raise StorageError(f"Failed to save action item: {str(e)}")

    async def get_open_action_items(self, user_id: str) -> List[ActionItem]:
        """Get open action items for a user."""
        try:
            def _get():
                with sqlite3.connect(self.db_path) as conn:
                    conn.row_factory = sqlite3.Row
                    cursor = conn.execute("""
                        SELECT * FROM action_items 
                        WHERE user_id = ? AND status IN ('backlog', 'in_progress')
                        ORDER BY created_at DESC
                    """, (user_id,))
                    return [dict(row) for row in cursor.fetchall()]

            rows = await asyncio.get_event_loop().run_in_executor(None, _get)
            
            action_items = []
            for row in rows:
                action_item = ActionItem(
                    id=UUID(row["id"]),
                    description=row["description"],
                    assignee=row["assignee"],
                    due_date=datetime.fromisoformat(row["due_date"]) if row["due_date"] else None,
                    priority=row["priority"],
                    status=row["status"],
                    context=row["context"],
                    session_id=UUID(row["session_id"]),
                    created_at=datetime.fromisoformat(row["created_at"])
                )
                action_items.append(action_item)
            
            return action_items

        except Exception as e:
            raise StorageError(f"Failed to get open action items: {str(e)}")

    async def save_document(self, document: Document) -> None:
        """Save document."""
        try:
            def _save():
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute("""
                        INSERT OR REPLACE INTO documents 
                        (id, title, content, file_type, metadata, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        str(document.id),
                        document.title,
                        document.content,
                        document.file_type,
                        json.dumps(document.metadata),
                        document.created_at.isoformat(),
                        document.updated_at.isoformat()
                    ))
                    conn.commit()

            await asyncio.get_event_loop().run_in_executor(None, _save)

        except Exception as e:
            raise StorageError(f"Failed to save document: {str(e)}")

    async def get_document(self, document_id: UUID) -> Optional[Document]:
        """Retrieve document by ID."""
        try:
            def _get():
                with sqlite3.connect(self.db_path) as conn:
                    conn.row_factory = sqlite3.Row
                    cursor = conn.execute(
                        "SELECT * FROM documents WHERE id = ?",
                        (str(document_id),)
                    )
                    row = cursor.fetchone()
                    return dict(row) if row else None

            row = await asyncio.get_event_loop().run_in_executor(None, _get)
            
            if not row:
                return None

            return Document(
                id=UUID(row["id"]),
                title=row["title"],
                content=row["content"],
                file_type=row["file_type"],
                metadata=json.loads(row["metadata"]),
                created_at=datetime.fromisoformat(row["created_at"]),
                updated_at=datetime.fromisoformat(row["updated_at"])
            )

        except Exception as e:
            raise StorageError(f"Failed to get document: {str(e)}")

    async def get_recent_sessions(self, user_id: str, limit: int = 10) -> List[Session]:
        """Get recent sessions for a user."""
        try:
            def _get():
                with sqlite3.connect(self.db_path) as conn:
                    conn.row_factory = sqlite3.Row
                    cursor = conn.execute("""
                        SELECT * FROM sessions 
                        WHERE user_id = ? 
                        ORDER BY created_at DESC 
                        LIMIT ?
                    """, (user_id, limit))
                    return [dict(row) for row in cursor.fetchall()]

            rows = await asyncio.get_event_loop().run_in_executor(None, _get)
            
            sessions = []
            for row in rows:
                session = Session(
                    id=UUID(row["id"]),
                    user_id=row["user_id"],
                    operation_type=row["operation_type"],
                    context_summary=row["context_summary"],
                    is_continuation=bool(row["is_continuation"]),
                    parent_session_id=UUID(row["parent_session_id"]) if row["parent_session_id"] else None,
                    created_at=datetime.fromisoformat(row["created_at"]),
                    updated_at=datetime.fromisoformat(row["updated_at"]),
                    finalized_at=datetime.fromisoformat(row["finalized_at"]) if row["finalized_at"] else None
                )
                sessions.append(session)
            
            return sessions

        except Exception as e:
            raise StorageError(f"Failed to get recent sessions: {str(e)}")
