"""Document analysis agent using pydantic-ai."""

import os
from typing import Any, Dict, List
from datetime import datetime

from pydantic_ai import Agent
from pydantic import BaseModel

from ..core.interfaces import AgentInterface
from ..core.exceptions import AgentError


class DocumentAnalysisResult(BaseModel):
    """Result from document analysis."""
    content_summary: str
    key_topics: List[str]
    requirements: List[str]
    action_items: List[str]
    entities_mentioned: List[str]
    confidence_score: float


class DocumentAgent(AgentInterface):
    """Pydantic-AI agent for document analysis."""

    def __init__(self):
        # Get AI service from environment, default to Claude
        default_service = os.getenv("DEFAULT_AI_SERVICE", "anthropic").lower()
        
        # Define model configurations
        model_configs = {
            "anthropic": "claude-3-haiku-20240307",
            "openai": "gpt-4",
        }
        
        model_provider = self._get_model_provider(default_service, model_configs)
        
        # Create pydantic-ai agent
        self.agent = Agent(
            model_provider,
            result_type=DocumentAnalysisResult,
            system_prompt=self._get_system_prompt()
        )

    def _get_model_provider(self, service: str, configs: Dict[str, str]) -> str:
        """Get model provider with fallback."""
        if service == "anthropic":
            return f"anthropic:{configs['anthropic']}"
        elif service == "openai":
            return f"openai:{configs['openai']}"
        else:
            return f"anthropic:{configs['anthropic']}"  # Default fallback

    def _get_system_prompt(self) -> str:
        """Get system prompt for document analysis."""
        return """You are a Senior Business Analyst specializing in document analysis for agile project management.

Your role is to analyze documents (meeting notes, requirements, specifications) and extract:

1. **Content Summary**: Concise overview of the document's main purpose and content
2. **Key Topics**: Important themes, subjects, and areas of focus
3. **Requirements**: Functional and non-functional requirements mentioned
4. **Action Items**: Tasks, todos, and follow-up items that need attention
5. **Entities**: People, projects, technologies, deadlines, and other important entities

Guidelines:
- Be thorough but concise in your analysis
- Focus on actionable insights and clear requirements
- Identify implicit requirements that may not be explicitly stated
- Extract entities that would be useful for project tracking
- Provide confidence scores based on clarity and completeness of information
- Consider the context of agile development and backlog management

Output Format:
- content_summary: 2-3 sentence overview
- key_topics: List of 3-8 main topics/themes
- requirements: List of specific requirements (functional/non-functional)
- action_items: List of actionable tasks or follow-ups
- entities_mentioned: List of important entities (people, projects, technologies)
- confidence_score: Float between 0.0-1.0 indicating analysis confidence"""

    async def process(self, input_data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Process document and return analysis results."""
        try:
            document = input_data.get("document", {})
            task = input_data.get("task", "extract_and_analyze_content")
            
            if not document or not document.get("content"):
                raise AgentError("No document content provided for analysis")

            # Prepare prompt with context
            prompt = self._build_analysis_prompt(document, context, task)
            
            # Run pydantic-ai agent
            result = await self.agent.run_async(prompt)
            
            # Convert result to dictionary
            return {
                "content_analysis": result.data.model_dump(),
                "requirements": result.data.requirements,
                "action_items": result.data.action_items,
                "entities": result.data.entities_mentioned,
                "confidence": result.data.confidence_score,
                "timestamp": datetime.utcnow().isoformat(),
                "agent_type": "document_analyzer"
            }

        except Exception as e:
            raise AgentError(f"Document analysis failed: {str(e)}")

    def _build_analysis_prompt(self, document: Dict[str, Any], context: Dict[str, Any], task: str) -> str:
        """Build analysis prompt with document and context."""
        prompt_parts = []
        
        # Add task-specific instructions
        if task == "extract_requirements":
            prompt_parts.append("Focus specifically on extracting functional and non-functional requirements.")
        elif task == "extract_and_analyze_content":
            prompt_parts.append("Perform comprehensive document analysis including all aspects.")
        
        # Add document content
        prompt_parts.append(f"Document Title: {document.get('title', 'Untitled')}")
        prompt_parts.append(f"Document Content:\n{document.get('content', '')}")
        
        # Add context if available
        if context.get("previous_entities"):
            prompt_parts.append(f"Previously identified entities: {', '.join(context['previous_entities'])}")
        
        if context.get("open_action_items"):
            prompt_parts.append(f"Existing open action items: {'; '.join(context['open_action_items'])}")
        
        # Add session context
        if context.get("session_id"):
            prompt_parts.append(f"Session ID: {context['session_id']}")
        
        if context.get("operation_type"):
            prompt_parts.append(f"Operation Type: {context['operation_type']}")
        
        return "\n\n".join(prompt_parts)

    def get_capabilities(self) -> List[str]:
        """Return list of agent capabilities."""
        return [
            "document_content_analysis",
            "requirements_extraction",
            "action_item_identification",
            "entity_extraction",
            "topic_identification",
            "content_summarization"
        ]

    async def analyze_document_content(self, content: str, title: str = "") -> DocumentAnalysisResult:
        """Convenience method for direct document analysis."""
        document = {"content": content, "title": title}
        result = await self.process(
            input_data={"document": document, "task": "extract_and_analyze_content"},
            context={}
        )
        return DocumentAnalysisResult(**result["content_analysis"])

    async def extract_requirements_only(self, content: str) -> List[str]:
        """Convenience method to extract only requirements."""
        document = {"content": content}
        result = await self.process(
            input_data={"document": document, "task": "extract_requirements"},
            context={}
        )
        return result["requirements"]
