from sentence_transformers import SentenceTransformer
from typing import List, Union
import numpy as np
import logging

logger = logging.getLogger(__name__)

class LocalEmbeddingService:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """
        Uses Sentence Transformers to generate embeddings locally.
        all-MiniLM-L6-v2 produces 384-dimensional vectors.
        """
        self.model_name = model_name
        self._model = None

    def _load_model(self):
        if self._model is None:
            logger.info(f"Loading SentenceTransformer model: {self.model_name}...")
            self._model = SentenceTransformer(self.model_name)

    def embed_text(self, text: Union[str, List[str]]) -> Union[List[float], List[List[float]]]:
        """Generate embeddings for text or list of texts."""
        self._load_model()
        embeddings = self._model.encode(text)
        
        if isinstance(text, str):
            return embeddings.tolist()
        return embeddings.tolist()

    @property
    def dimension(self) -> int:
        return 384
