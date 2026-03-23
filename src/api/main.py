"""FastAPI application for Smart Backlog Assistant V2."""

import os
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional
from uuid import UUID

import typer
import uvicorn
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ..core.models import Document, WorkflowState, Priority, Status
from ..core.exceptions import SmartBacklogError, WorkflowError, AgentError
from ..agents.document_agent import DocumentAgent
from ..storage.sqlite_storage import SQLiteStorage
from ..storage.session_manager import SessionManager
from ..workflows.document_analysis import DocumentAnalysisWorkflow


# Request/Response Models
class DocumentAnalysisRequest(BaseModel):
    """Request model for document analysis."""
    content: str = Field(..., min_length=1, description="Document content to analyze")
    title: str = Field(default="Untitled", description="Document title")
    user_id: Optional[str] = Field(None, description="User identifier for session continuity")
    continue_session: bool = Field(default=True, description="Whether to continue previous session")


class DocumentAnalysisResponse(BaseModel):
    """Response model for document analysis."""
    success: bool
    session_id: str
    document_id: str
    analysis: Dict[str, Any]
    requirements: list[str]
    action_items: list[str]
    entities: list[str]
    confidence: float
    processing_time_ms: float
    session_context: Dict[str, Any]


class SessionStatusResponse(BaseModel):
    """Response model for session status."""
    success: bool
    session_status: Dict[str, Any]


class HealthResponse(BaseModel):
    """Response model for health check."""
    status: str
    version: str
    timestamp: str


# Global components (initialized in lifespan)
storage: Optional[SQLiteStorage] = None
session_manager: Optional[SessionManager] = None
document_agent: Optional[DocumentAgent] = None
document_workflow: Optional[DocumentAnalysisWorkflow] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global storage, session_manager, document_agent, document_workflow
    
    try:
        # Initialize components
        storage = SQLiteStorage()
        session_manager = SessionManager(storage)
        document_agent = DocumentAgent()
        document_workflow = DocumentAnalysisWorkflow(document_agent, storage)
        
        print("✅ Smart Backlog Assistant V2 initialized successfully")
        yield
        
    except Exception as e:
        print(f"❌ Failed to initialize Smart Backlog Assistant V2: {e}")
        raise
    finally:
        print("🔄 Shutting down Smart Backlog Assistant V2")


# Create FastAPI app
app = FastAPI(
    title="Smart Backlog Assistant V2",
    description="Next-generation AI-powered backlog management system with LangGraph workflows and RAG capabilities",
    version="2.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_model=HealthResponse)
async def root():
    """Root endpoint with basic info."""
    from datetime import datetime
    return HealthResponse(
        status="healthy",
        version="2.0.0",
        timestamp=datetime.utcnow().isoformat()
    )


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    from datetime import datetime
    return HealthResponse(
        status="healthy",
        version="2.0.0", 
        timestamp=datetime.utcnow().isoformat()
    )


@app.post("/api/v1/documents/analyze", response_model=DocumentAnalysisResponse)
async def analyze_document(request: DocumentAnalysisRequest):
    """Analyze document using LangGraph workflow."""
    import time
    from datetime import datetime
    from uuid import uuid4
    
    start_time = time.time()
    
    try:
        if not document_workflow or not session_manager:
            raise HTTPException(status_code=500, detail="Service not initialized")
        
        # Create document
        document = Document(
            id=uuid4(),
            title=request.title,
            content=request.content,
            file_type="text/plain",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        # Save document
        await storage.save_document(document)
        
        # Create initial workflow state
        initial_state = WorkflowState(
            session_id=uuid4(),  # Will be updated by session manager
            user_id=request.user_id,
            operation_type="document_analysis",
            document=document,
            current_step="start",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        # Execute document analysis workflow
        final_state = await document_workflow.execute(initial_state)
        
        # Calculate processing time
        processing_time_ms = (time.time() - start_time) * 1000
        
        # Build response
        return DocumentAnalysisResponse(
            success=True,
            session_id=str(final_state.session_id),
            document_id=str(document.id),
            analysis={
                "content_summary": f"Analyzed document: {document.title}",
                "completed_steps": final_state.completed_steps,
                "failed_steps": final_state.failed_steps,
                "retry_count": final_state.retry_count
            },
            requirements=final_state.extracted_requirements,
            action_items=[item.description for item in final_state.open_action_items],
            entities=list(final_state.active_entities.keys()),
            confidence=0.85,  # Default confidence for MVP
            processing_time_ms=processing_time_ms,
            session_context={
                "is_continuation": len(final_state.previous_sessions) > 0,
                "previous_sessions": len(final_state.previous_sessions),
                "active_entities": len(final_state.active_entities),
                "open_action_items": len(final_state.open_action_items)
            }
        )
        
    except WorkflowError as e:
        raise HTTPException(status_code=422, detail=f"Workflow error: {str(e)}")
    except AgentError as e:
        raise HTTPException(status_code=422, detail=f"Agent error: {str(e)}")
    except SmartBacklogError as e:
        raise HTTPException(status_code=400, detail=f"Smart Backlog error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/api/v1/documents/upload", response_model=DocumentAnalysisResponse)
async def upload_and_analyze_document(
    file: UploadFile = File(...),
    user_id: Optional[str] = None,
    continue_session: bool = True
):
    """Upload and analyze document file."""
    try:
        # Read file content
        content = await file.read()
        
        # Decode content (assuming text file for MVP)
        try:
            text_content = content.decode('utf-8')
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="File must be text-based")
        
        # Create analysis request
        request = DocumentAnalysisRequest(
            content=text_content,
            title=file.filename or "Uploaded Document",
            user_id=user_id,
            continue_session=continue_session
        )
        
        # Analyze document
        return await analyze_document(request)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File upload error: {str(e)}")


@app.get("/api/v1/sessions/{session_id}/status", response_model=SessionStatusResponse)
async def get_session_status(session_id: str):
    """Get session status and context information."""
    try:
        if not session_manager:
            raise HTTPException(status_code=500, detail="Service not initialized")
        
        session_uuid = UUID(session_id)
        status = await session_manager.get_session_status(session_uuid)
        
        return SessionStatusResponse(
            success=True,
            session_status=status
        )
        
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid session ID format")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get session status: {str(e)}")


@app.get("/api/v1/workflows/definitions")
async def get_workflow_definitions():
    """Get available workflow definitions."""
    try:
        if not document_workflow:
            raise HTTPException(status_code=500, detail="Service not initialized")
        
        return {
            "workflows": [
                document_workflow.get_workflow_definition()
            ]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get workflow definitions: {str(e)}")


# CLI Application
cli_app = typer.Typer(help="Smart Backlog Assistant V2 CLI")


@cli_app.command()
def serve(
    host: str = typer.Option("0.0.0.0", help="Host to bind to"),
    port: int = typer.Option(8000, help="Port to bind to"),
    reload: bool = typer.Option(False, help="Enable auto-reload for development"),
):
    """Start the FastAPI server."""
    typer.echo("🚀 Starting Smart Backlog Assistant V2 API server...")
    uvicorn.run(
        "src.api.main:app",
        host=host,
        port=port,
        reload=reload
    )


@cli_app.command()
def analyze(
    file_path: str = typer.Argument(..., help="Path to document to analyze"),
    user_id: str = typer.Option(None, help="User ID for session continuity"),
    output: str = typer.Option(None, help="Output file path"),
):
    """Analyze a document using the CLI."""
    import asyncio
    import json
    from pathlib import Path
    
    async def _analyze():
        # Initialize components
        storage = SQLiteStorage()
        session_manager = SessionManager(storage)
        document_agent = DocumentAgent()
        document_workflow = DocumentAnalysisWorkflow(document_agent, storage)
        
        # Read file
        file_path_obj = Path(file_path)
        if not file_path_obj.exists():
            typer.echo(f"❌ File not found: {file_path}")
            raise typer.Exit(1)
        
        content = file_path_obj.read_text()
        
        # Create request
        request = DocumentAnalysisRequest(
            content=content,
            title=file_path_obj.name,
            user_id=user_id,
            continue_session=True
        )
        
        typer.echo(f"🔄 Analyzing document: {file_path}")
        
        # Create document and workflow state
        from datetime import datetime
        from uuid import uuid4
        
        document = Document(
            id=uuid4(),
            title=request.title,
            content=request.content,
            file_type="text/plain",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        initial_state = WorkflowState(
            session_id=uuid4(),
            user_id=request.user_id,
            operation_type="document_analysis",
            document=document,
            current_step="start",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        # Execute workflow
        final_state = await document_workflow.execute(initial_state)
        
        # Display results
        typer.echo("✅ Analysis completed!")
        typer.echo(f"📊 Session ID: {final_state.session_id}")
        typer.echo(f"📋 Requirements found: {len(final_state.extracted_requirements)}")
        typer.echo(f"📝 Action items: {len(final_state.open_action_items)}")
        typer.echo(f"🏷️  Entities: {len(final_state.active_entities)}")
        
        # Save output if requested
        if output:
            result = {
                "session_id": str(final_state.session_id),
                "document_id": str(document.id),
                "requirements": final_state.extracted_requirements,
                "action_items": [item.description for item in final_state.open_action_items],
                "entities": list(final_state.active_entities.keys()),
                "completed_steps": final_state.completed_steps
            }
            
            Path(output).write_text(json.dumps(result, indent=2))
            typer.echo(f"💾 Results saved to: {output}")
    
    try:
        asyncio.run(_analyze())
    except Exception as e:
        typer.echo(f"❌ Analysis failed: {str(e)}")
        raise typer.Exit(1)


@cli_app.command()
def status(
    session_id: str = typer.Argument(..., help="Session ID to check"),
):
    """Get session status."""
    import asyncio
    
    async def _status():
        storage = SQLiteStorage()
        session_manager = SessionManager(storage)
        
        try:
            session_uuid = UUID(session_id)
            status = await session_manager.get_session_status(session_uuid)
            
            typer.echo("📊 Session Status:")
            typer.echo(f"  Session ID: {status['session_id']}")
            typer.echo(f"  User ID: {status['user_id']}")
            typer.echo(f"  Operation: {status['operation_type']}")
            typer.echo(f"  Created: {status['created_at']}")
            typer.echo(f"  Finalized: {status['finalized_at'] or 'No'}")
            typer.echo(f"  Entities: {status['statistics']['active_entities']}")
            typer.echo(f"  Action Items: {status['statistics']['open_action_items']}")
            
        except ValueError:
            typer.echo("❌ Invalid session ID format")
            raise typer.Exit(1)
        except Exception as e:
            typer.echo(f"❌ Failed to get session status: {str(e)}")
            raise typer.Exit(1)
    
    asyncio.run(_status())


def cli():
    """Entry point for CLI."""
    cli_app()


if __name__ == "__main__":
    cli()
