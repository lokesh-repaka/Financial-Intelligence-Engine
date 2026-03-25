from abc import ABC, abstractmethod
from pydantic import BaseModel
from typing import Dict, Any, Optional

class ToolResult(BaseModel):
    score: float           # 0.0 – 1.0 normalized anomaly score
    is_anomaly: bool
    raw_output: Dict[str, Any]       # model-specific details for explainability
    confidence: float

class ITool(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Name of the tool (e.g., 'isolation_forest')."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Description of what the tool does, shown to Agent in prompt."""
        pass

    @abstractmethod
    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        """Execute the tool with given data, return scored result."""
        pass

    def set_model_path(self, path: str):
        """Optionally set a specific model file path to use for inference."""
        pass
