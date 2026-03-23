"""Document analysis workflow using LangGraph."""

import asyncio
from typing import Any, Dict, List
from uuid import UUID

from langgraph import StateGraph, END
from langchain_core.runnables import RunnableLambda

from ..core.models import WorkflowState, Document, Entity, ActionItem
from ..core.interfaces import WorkflowInterface, AgentInterface, StorageInterface
from ..core.exceptions import WorkflowError, AgentError


class DocumentAnalysisWorkflow(WorkflowInterface):
    """LangGraph workflow for comprehensive document analysis."""

    def __init__(
        self,
        document_agent: AgentInterface,
        storage: StorageInterface,
    ):
        self.document_agent = document_agent
        self.storage = storage
        self._workflow = self._build_workflow()

    def _build_workflow(self) -> StateGraph:
        """Build the LangGraph workflow."""
        workflow = StateGraph(WorkflowState)

        # Add nodes
        workflow.add_node("session_start", RunnableLambda(self._session_start_node))
        workflow.add_node("document_extraction", RunnableLambda(self._document_extraction_node))
        workflow.add_node("requirements_analysis", RunnableLambda(self._requirements_analysis_node))
        workflow.add_node("entity_extraction", RunnableLambda(self._entity_extraction_node))
        workflow.add_node("action_item_extraction", RunnableLambda(self._action_item_extraction_node))
        workflow.add_node("session_finalize", RunnableLambda(self._session_finalize_node))
        workflow.add_node("error_recovery", RunnableLambda(self._error_recovery_node))

        # Set entry point
        workflow.set_entry_point("session_start")

        # Add edges
        workflow.add_edge("session_start", "document_extraction")
        
        # Conditional routing after document extraction
        workflow.add_conditional_edges(
            "document_extraction",
            self._should_continue_analysis,
            {
                "continue": "requirements_analysis",
                "retry": "error_recovery",
                "end": END
            }
        )

        workflow.add_edge("requirements_analysis", "entity_extraction")
        workflow.add_edge("entity_extraction", "action_item_extraction")
        workflow.add_edge("action_item_extraction", "session_finalize")
        workflow.add_edge("session_finalize", END)

        # Error recovery routing
        workflow.add_conditional_edges(
            "error_recovery",
            self._should_retry,
            {
                "retry": "document_extraction",
                "end": END
            }
        )

        return workflow.compile()

    async def _session_start_node(self, state: WorkflowState) -> WorkflowState:
        """Initialize session and inject context."""
        try:
            state.current_step = "session_start"
            state.completed_steps.append("session_start")
            
            # Load previous session context if continuing
            if state.user_id:
                context = await self.storage.get_entities_for_user(state.user_id, limit=50)
                for entity in context:
                    state.active_entities[entity.name] = entity

                # Load open action items
                action_items = await self.storage.get_open_action_items(state.user_id)
                state.open_action_items = action_items

            return state

        except Exception as e:
            state.last_error = f"Session start failed: {str(e)}"
            state.failed_steps.append("session_start")
            raise WorkflowError(f"Session initialization failed: {str(e)}")

    async def _document_extraction_node(self, state: WorkflowState) -> WorkflowState:
        """Extract and analyze document content."""
        try:
            state.current_step = "document_extraction"
            
            if not state.document:
                raise WorkflowError("No document provided for analysis")

            # Prepare context for agent
            agent_context = {
                "session_id": str(state.session_id),
                "user_id": state.user_id,
                "operation_type": state.operation_type,
                "previous_entities": [entity.name for entity in state.active_entities.values()],
                "open_action_items": [item.description for item in state.open_action_items],
            }

            # Process document with agent
            result = await self.document_agent.process(
                input_data={
                    "document": state.document.model_dump(),
                    "task": "extract_and_analyze_content"
                },
                context=agent_context
            )

            # Update state with results
            if "content_analysis" in result:
                state.completed_steps.append("document_extraction")
                
            return state

        except AgentError as e:
            state.last_error = f"Document extraction failed: {str(e)}"
            state.failed_steps.append("document_extraction")
            state.retry_count += 1
            return state
        except Exception as e:
            state.last_error = f"Unexpected error in document extraction: {str(e)}"
            state.failed_steps.append("document_extraction")
            raise WorkflowError(f"Document extraction failed: {str(e)}")

    async def _requirements_analysis_node(self, state: WorkflowState) -> WorkflowState:
        """Analyze document for requirements."""
        try:
            state.current_step = "requirements_analysis"

            # Prepare context for requirements extraction
            agent_context = {
                "session_id": str(state.session_id),
                "document_content": state.document.content if state.document else "",
                "previous_requirements": state.extracted_requirements,
            }

            # Extract requirements using agent
            result = await self.document_agent.process(
                input_data={
                    "document": state.document.model_dump() if state.document else {},
                    "task": "extract_requirements"
                },
                context=agent_context
            )

            # Update state with extracted requirements
            if "requirements" in result:
                state.extracted_requirements.extend(result["requirements"])
                state.completed_steps.append("requirements_analysis")

            return state

        except Exception as e:
            state.last_error = f"Requirements analysis failed: {str(e)}"
            state.failed_steps.append("requirements_analysis")
            raise WorkflowError(f"Requirements analysis failed: {str(e)}")

    async def _entity_extraction_node(self, state: WorkflowState) -> WorkflowState:
        """Extract entities from document and conversation."""
        try:
            state.current_step = "entity_extraction"

            # Build conversation text from document and context
            conversation_text = ""
            if state.document:
                conversation_text += f"Document: {state.document.content}\n"
            
            # Add requirements to conversation
            if state.extracted_requirements:
                conversation_text += f"Requirements: {'; '.join(state.extracted_requirements)}\n"

            # Extract entities using simple pattern matching for MVP
            # TODO: Replace with proper NLP entity extraction in Phase 3
            entities = await self._extract_entities_simple(conversation_text, state.session_id)
            
            # Update active entities
            for entity in entities:
                state.active_entities[entity.name] = entity
                await self.storage.save_entity(entity)

            state.completed_steps.append("entity_extraction")
            return state

        except Exception as e:
            state.last_error = f"Entity extraction failed: {str(e)}"
            state.failed_steps.append("entity_extraction")
            raise WorkflowError(f"Entity extraction failed: {str(e)}")

    async def _action_item_extraction_node(self, state: WorkflowState) -> WorkflowState:
        """Extract action items from document."""
        try:
            state.current_step = "action_item_extraction"

            # Simple action item extraction for MVP
            action_items = await self._extract_action_items_simple(
                state.document.content if state.document else "",
                state.session_id
            )

            # Save action items
            for item in action_items:
                state.open_action_items.append(item)
                await self.storage.save_action_item(item)

            state.completed_steps.append("action_item_extraction")
            return state

        except Exception as e:
            state.last_error = f"Action item extraction failed: {str(e)}"
            state.failed_steps.append("action_item_extraction")
            raise WorkflowError(f"Action item extraction failed: {str(e)}")

    async def _session_finalize_node(self, state: WorkflowState) -> WorkflowState:
        """Finalize session and save results."""
        try:
            state.current_step = "session_finalize"

            # Create session summary
            session = await self.storage.get_session(state.session_id)
            if session:
                session.context_summary = f"Analyzed document: {state.document.title if state.document else 'Unknown'}. " \
                                        f"Extracted {len(state.extracted_requirements)} requirements, " \
                                        f"{len(state.active_entities)} entities, " \
                                        f"{len(state.open_action_items)} action items."
                session.finalized_at = state.updated_at
                await self.storage.save_session(session)

            state.completed_steps.append("session_finalize")
            return state

        except Exception as e:
            state.last_error = f"Session finalization failed: {str(e)}"
            state.failed_steps.append("session_finalize")
            raise WorkflowError(f"Session finalization failed: {str(e)}")

    async def _error_recovery_node(self, state: WorkflowState) -> WorkflowState:
        """Handle errors and attempt recovery."""
        state.current_step = "error_recovery"
        
        # Log error for monitoring
        print(f"Error recovery triggered: {state.last_error}")
        
        # Simple recovery strategy: wait and retry
        await asyncio.sleep(1)
        
        return state

    def _should_continue_analysis(self, state: WorkflowState) -> str:
        """Determine if analysis should continue."""
        if state.last_error and state.retry_count < 3:
            return "retry"
        elif state.last_error and state.retry_count >= 3:
            return "end"
        else:
            return "continue"

    def _should_retry(self, state: WorkflowState) -> str:
        """Determine if operation should be retried."""
        if state.retry_count < 3:
            return "retry"
        else:
            return "end"

    async def _extract_entities_simple(self, text: str, session_id: UUID) -> List[Entity]:
        """Simple entity extraction for MVP (replace with NLP in Phase 3)."""
        from ..core.models import EntityType
        from datetime import datetime
        
        entities = []
        
        # Simple keyword-based entity extraction
        keywords = {
            EntityType.PROJECT: ["project", "system", "application", "platform"],
            EntityType.PERSON: ["team", "user", "customer", "stakeholder"],
            EntityType.TECHNOLOGY: ["API", "database", "framework", "service"],
            EntityType.REQUIREMENT: ["must", "should", "requirement", "feature"],
        }
        
        for entity_type, words in keywords.items():
            for word in words:
                if word.lower() in text.lower():
                    entity = Entity(
                        name=word,
                        type=entity_type,
                        value=word,
                        confidence=0.8,
                        context=f"Found in document analysis",
                        session_id=session_id
                    )
                    entities.append(entity)
        
        return entities

    async def _extract_action_items_simple(self, text: str, session_id: UUID) -> List[ActionItem]:
        """Simple action item extraction for MVP."""
        from ..core.models import Priority, Status
        
        action_items = []
        
        # Look for action patterns
        action_patterns = [
            "need to", "should", "must", "action item", "todo", "implement", "create", "build"
        ]
        
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if any(pattern in line.lower() for pattern in action_patterns) and len(line) > 10:
                action_item = ActionItem(
                    description=line[:200],  # Truncate long descriptions
                    priority=Priority.MEDIUM,
                    status=Status.BACKLOG,
                    context="Extracted from document analysis",
                    session_id=session_id
                )
                action_items.append(action_item)
        
        return action_items

    async def execute(self, initial_state: WorkflowState) -> WorkflowState:
        """Execute the document analysis workflow."""
        try:
            result = await self._workflow.ainvoke(initial_state)
            return result
        except Exception as e:
            raise WorkflowError(f"Workflow execution failed: {str(e)}")

    def get_workflow_definition(self) -> Dict[str, Any]:
        """Return workflow definition for inspection."""
        return {
            "name": "DocumentAnalysisWorkflow",
            "description": "Comprehensive document analysis with entity and action item extraction",
            "nodes": [
                "session_start",
                "document_extraction", 
                "requirements_analysis",
                "entity_extraction",
                "action_item_extraction",
                "session_finalize",
                "error_recovery"
            ],
            "capabilities": [
                "document_content_extraction",
                "requirements_identification",
                "entity_extraction",
                "action_item_extraction",
                "session_continuity"
            ]
        }

    async def resume(self, state: WorkflowState, from_step: str) -> WorkflowState:
        """Resume workflow from a specific step."""
        # For MVP, simple resume by setting current step
        state.current_step = from_step
        return await self.execute(state)
