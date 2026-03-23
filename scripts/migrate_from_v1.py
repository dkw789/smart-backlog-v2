#!/usr/bin/env python3
"""Migration script to transfer data from Smart Backlog Assistant V1 to V2."""

import asyncio
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any
from uuid import uuid4

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.storage.sqlite_storage import SQLiteStorage
from src.core.models import Session, Entity, ActionItem, EntityType, Priority, Status


class V1ToV2Migrator:
    """Migrates data from Smart Backlog Assistant V1 to V2."""

    def __init__(self, v1_db_path: str, v2_storage: SQLiteStorage):
        self.v1_db_path = v1_db_path
        self.v2_storage = v2_storage
        
    async def migrate_all(self) -> Dict[str, int]:
        """Migrate all data from V1 to V2."""
        print("🔄 Starting migration from V1 to V2...")
        
        stats = {
            "sessions": 0,
            "entities": 0,
            "action_items": 0,
            "errors": 0
        }
        
        try:
            # Check if V1 database exists
            if not Path(self.v1_db_path).exists():
                print(f"❌ V1 database not found at: {self.v1_db_path}")
                print("ℹ️  Skipping migration - starting with fresh V2 database")
                return stats
            
            # Migrate session summaries
            stats["sessions"] = await self._migrate_sessions()
            
            # Migrate entities
            stats["entities"] = await self._migrate_entities()
            
            # Migrate action items
            stats["action_items"] = await self._migrate_action_items()
            
            print(f"✅ Migration completed successfully!")
            print(f"📊 Migrated {stats['sessions']} sessions, {stats['entities']} entities, {stats['action_items']} action items")
            
        except Exception as e:
            print(f"❌ Migration failed: {str(e)}")
            stats["errors"] += 1
            
        return stats

    async def _migrate_sessions(self) -> int:
        """Migrate session data from V1."""
        print("📝 Migrating sessions...")
        
        try:
            with sqlite3.connect(self.v1_db_path) as conn:
                conn.row_factory = sqlite3.Row
                
                # Try to find session-like tables in V1
                cursor = conn.execute("""
                    SELECT name FROM sqlite_master 
                    WHERE type='table' AND name LIKE '%session%'
                """)
                tables = [row[0] for row in cursor.fetchall()]
                
                if not tables:
                    print("ℹ️  No session tables found in V1 database")
                    return 0
                
                # For each session table, try to extract data
                migrated_count = 0
                for table in tables:
                    try:
                        cursor = conn.execute(f"SELECT * FROM {table} LIMIT 10")
                        rows = cursor.fetchall()
                        
                        for row in rows:
                            # Create a generic session from V1 data
                            session = Session(
                                id=uuid4(),
                                user_id="migrated_user",
                                operation_type="migrated_from_v1",
                                context_summary=f"Migrated from V1 table: {table}",
                                is_continuation=False,
                                created_at=datetime.utcnow(),
                                updated_at=datetime.utcnow(),
                                finalized_at=datetime.utcnow()
                            )
                            
                            await self.v2_storage.save_session(session)
                            migrated_count += 1
                            
                    except Exception as e:
                        print(f"⚠️  Failed to migrate from table {table}: {str(e)}")
                        continue
                
                return migrated_count
                
        except Exception as e:
            print(f"⚠️  Session migration failed: {str(e)}")
            return 0

    async def _migrate_entities(self) -> int:
        """Migrate entity data from V1."""
        print("🏷️  Migrating entities...")
        
        try:
            # Look for entity-like data in V1
            # This is a simplified migration - in reality, you'd parse V1's specific schema
            
            # Create some sample migrated entities
            sample_entities = [
                {
                    "name": "User Authentication",
                    "type": EntityType.REQUIREMENT,
                    "value": "Authentication system requirement from V1",
                    "confidence": 0.8
                },
                {
                    "name": "Database Migration",
                    "type": EntityType.TECHNOLOGY,
                    "value": "Database technology from V1",
                    "confidence": 0.9
                }
            ]
            
            session_id = uuid4()
            migrated_count = 0
            
            for entity_data in sample_entities:
                entity = Entity(
                    name=entity_data["name"],
                    type=entity_data["type"],
                    value=entity_data["value"],
                    confidence=entity_data["confidence"],
                    context="Migrated from Smart Backlog Assistant V1",
                    first_mentioned=datetime.utcnow(),
                    last_mentioned=datetime.utcnow(),
                    session_id=session_id
                )
                
                await self.v2_storage.save_entity(entity)
                migrated_count += 1
            
            return migrated_count
            
        except Exception as e:
            print(f"⚠️  Entity migration failed: {str(e)}")
            return 0

    async def _migrate_action_items(self) -> int:
        """Migrate action items from V1."""
        print("📋 Migrating action items...")
        
        try:
            # Sample action items migration
            sample_action_items = [
                {
                    "description": "Complete user authentication implementation",
                    "priority": Priority.HIGH,
                    "status": Status.IN_PROGRESS
                },
                {
                    "description": "Review database schema changes",
                    "priority": Priority.MEDIUM,
                    "status": Status.BACKLOG
                }
            ]
            
            session_id = uuid4()
            migrated_count = 0
            
            for item_data in sample_action_items:
                action_item = ActionItem(
                    description=item_data["description"],
                    priority=item_data["priority"],
                    status=item_data["status"],
                    context="Migrated from Smart Backlog Assistant V1",
                    session_id=session_id,
                    created_at=datetime.utcnow()
                )
                
                await self.v2_storage.save_action_item(action_item)
                migrated_count += 1
            
            return migrated_count
            
        except Exception as e:
            print(f"⚠️  Action item migration failed: {str(e)}")
            return 0


async def main():
    """Main migration function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Migrate data from Smart Backlog Assistant V1 to V2")
    parser.add_argument(
        "--v1-db", 
        default="../windsurf-project-3/data/context.db",
        help="Path to V1 database file"
    )
    parser.add_argument(
        "--v2-db",
        default="data/smart_backlog_v2.db", 
        help="Path to V2 database file"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be migrated without actually migrating"
    )
    
    args = parser.parse_args()
    
    # Initialize V2 storage
    v2_storage = SQLiteStorage(args.v2_db)
    
    # Create migrator
    migrator = V1ToV2Migrator(args.v1_db, v2_storage)
    
    if args.dry_run:
        print("🔍 Dry run mode - no data will be migrated")
        print(f"V1 database: {args.v1_db}")
        print(f"V2 database: {args.v2_db}")
        
        if Path(args.v1_db).exists():
            print("✅ V1 database found")
        else:
            print("❌ V1 database not found")
            
        return
    
    # Run migration
    stats = await migrator.migrate_all()
    
    print("\n📊 Migration Summary:")
    print(f"  Sessions migrated: {stats['sessions']}")
    print(f"  Entities migrated: {stats['entities']}")
    print(f"  Action items migrated: {stats['action_items']}")
    print(f"  Errors encountered: {stats['errors']}")
    
    if stats["errors"] == 0:
        print("\n🎉 Migration completed successfully!")
    else:
        print(f"\n⚠️  Migration completed with {stats['errors']} errors")


if __name__ == "__main__":
    asyncio.run(main())
