from abc import ABC, abstractmethod
from pydantic import BaseModel
from typing import List, TypeVar, Type

T = TypeVar("T", bound=BaseModel)

class ILLMClient(ABC):
    @abstractmethod
    async def complete(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        """Send a prompt, return the text response."""
        pass

    @abstractmethod
    async def complete_structured(
        self, system_prompt: str, user_prompt: str, schema: Type[T], temperature: float = 0.2
    ) -> T:
        """Send a prompt, parse response as a Pydantic model (JSON mode)."""
        pass

    @abstractmethod
    async def embed(self, text: str) -> List[float]:
        """Return embedding vector using primary provider (e.g. OpenAI)."""
        pass

    @abstractmethod
    async def embed_local(self, text: str) -> List[float]:
        """Return embedding vector using local sentence-transformers."""
        pass
