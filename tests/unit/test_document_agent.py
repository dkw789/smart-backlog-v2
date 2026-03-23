"""Unit tests for DocumentAgent."""

import pytest
from unittest.mock import Mock, AsyncMock

from src.agents.document_agent import DocumentAgent, DocumentAnalysisResult
from src.core.exceptions import AgentError


class TestDocumentAgent:
    """Test DocumentAgent functionality."""

    @pytest.fixture
    def document_agent(self):
        """Create DocumentAgent instance for testing."""
        return DocumentAgent()

    @pytest.fixture
    def sample_document(self):
        """Sample document for testing."""
        return {
            "title": "Test Meeting Notes",
            "content": """
            Meeting Notes - Sprint Planning
            
            Attendees: John, Sarah, Mike
            
            Requirements discussed:
            - User authentication system needs to be implemented
            - Database migration should be completed by Friday
            - API rate limiting must be added for security
            
            Action items:
            - John will implement OAuth integration
            - Sarah needs to review database schema
            - Mike should set up monitoring dashboard
            
            Decisions made:
            - We will use PostgreSQL for the main database
            - React will be our frontend framework
            - Deploy to AWS using Docker containers
            """
        }

    def test_get_capabilities(self, document_agent):
        """Test agent capabilities."""
        capabilities = document_agent.get_capabilities()
        
        assert isinstance(capabilities, list)
        assert "document_content_analysis" in capabilities
        assert "requirements_extraction" in capabilities
        assert "action_item_identification" in capabilities
        assert "entity_extraction" in capabilities

    @pytest.mark.asyncio
    async def test_process_document_success(self, document_agent, sample_document):
        """Test successful document processing."""
        # Mock the pydantic-ai agent
        mock_result = Mock()
        mock_result.data = DocumentAnalysisResult(
            content_summary="Sprint planning meeting with requirements and action items",
            key_topics=["authentication", "database", "API", "deployment"],
            requirements=[
                "User authentication system needs to be implemented",
                "Database migration should be completed by Friday",
                "API rate limiting must be added for security"
            ],
            action_items=[
                "John will implement OAuth integration",
                "Sarah needs to review database schema", 
                "Mike should set up monitoring dashboard"
            ],
            entities_mentioned=["John", "Sarah", "Mike", "PostgreSQL", "React", "AWS"],
            confidence_score=0.9
        )
        
        document_agent.agent.run_async = AsyncMock(return_value=mock_result)
        
        # Test processing
        result = await document_agent.process(
            input_data={"document": sample_document, "task": "extract_and_analyze_content"},
            context={"session_id": "test-session"}
        )
        
        # Verify results
        assert result["content_analysis"]["content_summary"] == "Sprint planning meeting with requirements and action items"
        assert len(result["requirements"]) == 3
        assert len(result["action_items"]) == 3
        assert len(result["entities"]) == 6
        assert result["confidence"] == 0.9
        assert result["agent_type"] == "document_analyzer"

    @pytest.mark.asyncio
    async def test_process_empty_document(self, document_agent):
        """Test processing empty document raises error."""
        with pytest.raises(AgentError, match="No document content provided"):
            await document_agent.process(
                input_data={"document": {}, "task": "extract_and_analyze_content"},
                context={}
            )

    @pytest.mark.asyncio
    async def test_extract_requirements_only(self, document_agent, sample_document):
        """Test requirements-only extraction."""
        # Mock the pydantic-ai agent
        mock_result = Mock()
        mock_result.data = DocumentAnalysisResult(
            content_summary="Requirements extraction",
            key_topics=["authentication", "database", "API"],
            requirements=[
                "User authentication system needs to be implemented",
                "Database migration should be completed by Friday"
            ],
            action_items=[],
            entities_mentioned=[],
            confidence_score=0.85
        )
        
        document_agent.agent.run_async = AsyncMock(return_value=mock_result)
        
        # Test requirements extraction
        requirements = await document_agent.extract_requirements_only(sample_document["content"])
        
        assert len(requirements) == 2
        assert "User authentication system needs to be implemented" in requirements

    def test_build_analysis_prompt(self, document_agent, sample_document):
        """Test prompt building with context."""
        context = {
            "session_id": "test-session",
            "previous_entities": ["User", "Database"],
            "open_action_items": ["Review API design"],
            "operation_type": "document_analysis"
        }
        
        prompt = document_agent._build_analysis_prompt(
            sample_document, context, "extract_and_analyze_content"
        )
        
        assert "Test Meeting Notes" in prompt
        assert "Session ID: test-session" in prompt
        assert "Previously identified entities: User, Database" in prompt
        assert "Existing open action items: Review API design" in prompt
        assert "Operation Type: document_analysis" in prompt
