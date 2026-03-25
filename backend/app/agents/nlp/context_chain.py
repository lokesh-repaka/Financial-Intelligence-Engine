from typing import List, Dict, Any, Optional
import logging
from langchain_openai import ChatOpenAI

try:
    from langchain.memory import ConversationBufferMemory
    from langchain.chains import ConversationChain
    from langchain.prompts import PromptTemplate
except ImportError:
    # Handle the specific environment's modularization (LangChain 0.1+ / LangGraph environment)
    from langchain_classic.memory import ConversationBufferMemory
    from langchain_classic.chains import ConversationChain
    try:
        from langchain_core.prompts import PromptTemplate
    except ImportError:
        from langchain_classic.prompts import PromptTemplate

from app.config import settings

logger = logging.getLogger(__name__)

class ContextChain:
    def __init__(self):
        self._llm = ChatOpenAI(
            api_key=settings.OPENAI_API_KEY,
            model=settings.LLM_MODEL,
            temperature=0
        )
        self._memory = ConversationBufferMemory()
        
        template = """The following is a conversation between a human and a Financial AI Assistant.
The assistant is professional, precise, and helps analyze financial anomalies and transaction data.

Current conversation:
{history}
Human: {input}
AI Assistant:"""

        prompt = PromptTemplate(input_variables=["history", "input"], template=template)
        
        self._chain = ConversationChain(
            llm=self._llm,
            memory=self._memory,
            prompt=prompt,
            verbose=False
        )

    async def get_response(self, user_input: str, context_data: Optional[str] = None) -> str:
        """
        Generates a conversational response. 
        """
        full_input = user_input
        if context_data:
            full_input = f"CONTEXT DATA: {context_data}\n\nUSER QUESTION: {user_input}"
            
        try:
            # Predict
            response = self._chain.predict(input=full_input)
            return response
        except Exception as e:
            logger.error(f"Context chain prediction failed: {e}")
            return "I encountered an error processing your request."
