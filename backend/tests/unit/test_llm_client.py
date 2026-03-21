import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.infrastructure.llm.openai_client import OpenAIClient
from app.core.exceptions import LLMError
from pydantic import BaseModel

class SampleSchema(BaseModel):
    name: str
    age: int

@pytest.mark.asyncio
async def test_openai_complete_success():
    # Arrange
    with patch("openai.AsyncOpenAI") as mock_openai:
        mock_instance = mock_openai.return_value
        mock_instance.chat.completions.create = AsyncMock()
        mock_instance.chat.completions.create.return_value = MagicMock(
            choices=[MagicMock(message=MagicMock(content="Hello world"))]
        )
        
        client = OpenAIClient(api_key="test_key")
        
        # Act
        result = await client.complete("sys", "user")
        
        # Assert
        assert result == "Hello world"
        mock_instance.chat.completions.create.assert_called_once()

@pytest.mark.asyncio
async def test_openai_complete_structured_success():
    # Arrange
    with patch("openai.AsyncOpenAI") as mock_openai:
        mock_instance = mock_openai.return_value
        mock_instance.chat.completions.create = AsyncMock()
        mock_instance.chat.completions.create.return_value = MagicMock(
            choices=[MagicMock(message=MagicMock(content='{"name": "John", "age": 30}'))]
        )
        
        client = OpenAIClient(api_key="test_key")
        
        # Act
        result = await client.complete_structured("sys", "user", SampleSchema)
        
        # Assert
        assert result.name == "John"
        assert result.age == 30

@pytest.mark.asyncio
async def test_openai_error_handling():
    # Arrange
    with patch("openai.AsyncOpenAI") as mock_openai:
        mock_instance = mock_openai.return_value
        mock_instance.chat.completions.create = AsyncMock(side_effect=Exception("OpenAI Down"))
        
        client = OpenAIClient(api_key="test_key")
        
        # Act & Assert
        with pytest.raises(LLMError) as exc:
            await client.complete("sys", "user")
        assert "OpenAI completion failed" in str(exc.value)
