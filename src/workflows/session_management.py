"""Session management workflow using LangGraph."""

from typing import Any, Dict
from uuid import UUID

from langgraph import StateGraph, END
from langchain_core.runnables import RunnableLambda

from ..core.models import WorkflowState
from ..core.interfaces import WorkflowInterface, SessionManagerInterface
from ..core.exceptions import WorkflowError, SessionError


class SessionManagementWorkflow(WorkflowInterface):
    """LangGraph workflow for session lifecycle management."""

    def __init__(self, session_manager: SessionManagerInterface):
        self.session_manager = session_manager
        self._workflow = self._build_workflow()

    def _build_workflow(self) -> StateGraph:
        """Build the session management workflow."""
        workflow = StateGraph(WorkflowState)

        # Add nodes
        workflow.add_node("initialize_session", RunnableLambda(self._initialize_session_node))
        workflow.add_node("load_context", RunnableLambda(self._load_context_node))
        workflow.add_node("finalize_session", RunnableLambda(self._finalize_session_node))

        # Set entry point
        workflow.set_entry_point("initialize_session")

        # Add edges
        workflow.add_edge("initialize_session", "load_context")
        workflow.add_edge("load_context", END)
        workflow.add_edge("finalize_session", END)

        return workflow.compile()

    async def _initialize_session_node(self, state: WorkflowState) -> WorkflowState:
        """Initialize new session."""
        try:
            session = await self.session_manager.start_session(
                user_id=state.user_id,
                operation_type=state.operation_type,
                continue_previous=True
            )
            
            state.session_id = session.id
            state.completed_steps.append("initialize_session")
            
            return state

        except SessionError as e:
            state.last_error = f"Session initialization failed: {str(e)}"
            state.failed_steps.append("initialize_session")
            raise WorkflowError(f"Session initialization failed: {str(e)}")

    async def _load_context_node(self, state: WorkflowState) -> WorkflowState:
        """Load context from previous sessions."""
        try:
            if state.user_id:
                context = await self.session_manager.get_session_context(
                    state.user_id, 
                    state.operation_type
                )
                
                # Update state with loaded context
                state.previous_sessions = context.get("recent_sessions", [])
                
                # Load active entities
                for entity_data in context.get("active_entities", []):
                    # Convert to Entity objects would be done here in full implementation
                    pass
                
                # Load open action items
                for item_data in context.get("open_action_items", []):
                    # Convert to ActionItem objects would be done here in full implementation
                    pass

            state.completed_steps.append("load_context")
            return state

        except Exception as e:
            state.last_error = f"Context loading failed: {str(e)}"
            state.failed_steps.append("load_context")
            raise WorkflowError(f"Context loading failed: {str(e)}")

    async def _finalize_session_node(self, state: WorkflowState) -> WorkflowState:
        """Finalize session and save results."""
        try:
            await self.session_manager.finalize_session(state.session_id)
            state.completed_steps.append("finalize_session")
            return state

        except SessionError as e:
            state.last_error = f"Session finalization failed: {str(e)}"
            state.failed_steps.append("finalize_session")
            raise WorkflowError(f"Session finalization failed: {str(e)}")

    async def execute(self, initial_state: WorkflowState) -> WorkflowState:
        """Execute the session management workflow."""
        try:
            result = await self._workflow.ainvoke(initial_state)
            return result
        except Exception as e:
            raise WorkflowError(f"Session workflow execution failed: {str(e)}")

    def get_workflow_definition(self) -> Dict[str, Any]:
        """Return workflow definition for inspection."""
        return {
            "name": "SessionManagementWorkflow",
            "description": "Session lifecycle management with context loading and finalization",
            "nodes": [
                "initialize_session",
                "load_context", 
                "finalize_session"
            ],
            "capabilities": [
                "session_initialization",
                "context_loading",
                "session_finalization"
            ]
        }

    async def resume(self, state: WorkflowState, from_step: str) -> WorkflowState:
        """Resume workflow from a specific step."""
        state.current_step = from_step
        return await self.execute(state)
