from typing import List, Type, TypeVar
import openai
from pydantic import BaseModel
from app.core.interfaces.llm_interface import ILLMClient
from app.core.exceptions import LLMError
from app.config import settings

T = TypeVar("T", bound=BaseModel)

class OpenAIClient(ILLMClient):
    def __init__(self, api_key: str, model: str = settings.LLM_MODEL, base_url: str = settings.LLM_BASE_URL):
        self.client = openai.AsyncOpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    async def complete(self, system_prompt: str, user_prompt: str, temperature: float = 0.2, max_tokens: int = 4096) -> str:
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            raise LLMError(f"OpenAI completion failed: {str(e)}")

    async def complete_structured(
        self, system_prompt: str, user_prompt: str, schema: Type[T], temperature: float = 0.2, max_tokens: int = 4096
    ) -> T:
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=temperature,
                max_tokens=max_tokens,
            )
            content = response.choices[0].message.content
            if not content:
                raise LLMError("OpenAI returned empty content for structured response")
            return schema.model_validate_json(content)
        except Exception as e:
            raise LLMError(f"OpenAI structured completion failed: {str(e)}")

    async def embed(self, text: str) -> List[float]:
        try:
            response = await self.client.embeddings.create(
                model="text-embedding-3-small",
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            raise LLMError(f"OpenAI embedding failed: {str(e)}")

    async def embed_local(self, text: str) -> List[float]:
        try:
            from app.services.embedding_service import LocalEmbeddingService
            # Simple singleton-like behavior inside the client
            if not hasattr(self, "_local_embed"):
                self._local_embed = LocalEmbeddingService()
            return self._local_embed.embed_text(text)
        except Exception as e:
            raise LLMError(f"Local embedding failed: {str(e)}")
