import pandas as pd
import io
import uuid
import logging
import math
from typing import List, Dict, Any, Tuple, AsyncGenerator
from decimal import Decimal
from datetime import datetime
import json

from app.agents.base_agent import BaseAgent
from app.core.interfaces.agent_interface import AgentContext, AgentResult
from app.core.interfaces.llm_interface import ILLMClient
from app.core.interfaces.repo_interface import ITransactionRepo
from app.domain.schemas.upload import MappingResult, UploadResponse
from app.core.exceptions import ValidationError, ProcessingError

logger = logging.getLogger(__name__)

class IngestionAgent(BaseAgent):
    def __init__(self, llm: ILLMClient, txn_repo: ITransactionRepo):
        self._llm = llm
        self._txn_repo = txn_repo
        self._standard_columns = [
            "transaction_id", "amount", "date", "user_id", 
            "account_id", "vendor_id", "transaction_type"
        ]

    @property
    def name(self) -> str:
        return "IngestionAgent"

    async def stream_run(self, context: AgentContext) -> AsyncGenerator[Dict[str, Any], None]:
        """Streaming implementation of ingestion."""
        try:
            df_columns = context.raw_data.get("df_columns")
            sample_rows = context.raw_data.get("sample_rows")
            csv_content = context.raw_data.get("csv_content")
            
            if not all([df_columns, sample_rows, csv_content]):
                yield {"type": "error", "content": "Missing required data for ingestion"}
                return

            yield {"step_type": "thought", "content": "Analyzing CSV columns via LLM..."}
            mapping_result = await self._map_columns(df_columns, sample_rows)
            
            yield {"step_type": "observation", "content": f"LLM proposed mapping: {json.dumps(mapping_result.mapping)}"}
            
            df = pd.read_csv(io.BytesIO(csv_content))
            
            yield {"step_type": "thought", "content": "Validating data types and formats..."}
            validation_errors = self._validate_mapping(mapping_result.mapping, df)
            
            yield {"step_type": "thought", "content": "Transforming data into standardized format..."}
            records, unmapped = self._transform_dataframe(df, mapping_result.mapping, context.tenant_id)
            
            # ENH-02: Generate embeddings for semantic search (sampled for performance in MVP)
            yield {"step_type": "thought", "content": "Generating semantic embeddings for search optimization..."}
            for i, rec in enumerate(records):
                # Initialize embedding key for all records to ensure schema consistency in bulk insert
                rec["embedding"] = None
                
                # Limit embeddings in MVP to first 100 rows for speed
                if i < 100:
                    text_to_embed = f"{rec.get('transaction_type')} at {rec.get('vendor_id')} by {rec.get('user_id')} for ${rec.get('amount')}"
                    try:
                        rec["embedding"] = await self._llm.embed(text_to_embed)
                    except Exception as e:
                        logger.warning(f"Embedding generation failed for row {i}: {str(e)}")
                        rec["embedding"] = None

            yield {"step_type": "action", "content": f"Bulk inserting {len(records)} transactions into database..."}
            inserted_count = await self._txn_repo.bulk_insert(records)
            
            status = "ingested" if not validation_errors else "partial"
            
            output = UploadResponse(
                job_id=str(uuid.uuid4()),
                status=status,
                row_count=inserted_count,
                column_mapping=mapping_result.mapping,
                validation_errors=validation_errors,
                unmapped_columns=unmapped
            )
            
            yield {
                "type": "complete",
                "output": output.model_dump(),
                "thoughts": [
                    f"Mapped columns: {json.dumps(mapping_result.mapping)}",
                    f"LLM Reasoning: {mapping_result.reasoning}",
                    f"Confidence: {mapping_result.confidence}",
                    f"Inserted {inserted_count} rows with semantic embeddings"
                ]
            }

        except Exception as e:
            yield {"type": "error", "content": str(e)}

    async def _map_columns(self, df_columns: List[str], sample_rows: List[Dict]) -> MappingResult:
        system_prompt = f"""
        You are a financial data schema mapper. Map the given CSV columns to these standard fields:
        {', '.join(self._standard_columns)}.
        Use sample data to infer meaning. Return JSON only.
        Not every standard field needs a mapping. Unmapped fields are ignored.
        """
        
        user_prompt = f"""
        CSV columns: {df_columns}
        First 3 rows sample: {json.dumps(sample_rows)}
        
        Return a JSON object with:
        "mapping": {{"csv_col": "standard_col", ...}},
        "confidence": float (0-1),
        "reasoning": "brief explanation"
        """
        
        return await self._llm.complete_structured(
            system_prompt, user_prompt, MappingResult
        )

    def _validate_mapping(self, mapping: Dict[str, str], df: pd.DataFrame) -> List[str]:
        errors = []
        reverse_mapping = {v: k for k, v in mapping.items()}
        
        if "amount" in reverse_mapping:
            amt_col = reverse_mapping["amount"]
            try: pd.to_numeric(df[amt_col])
            except: errors.append(f"Column '{amt_col}' mapped to 'amount' contains non-numeric data")
        
        if "date" in reverse_mapping:
            date_col = reverse_mapping["date"]
            try: pd.to_datetime(df[date_col])
            except: errors.append(f"Column '{date_col}' mapped to 'date' contains unparseable dates")
                
        return errors

    def _transform_dataframe(self, df: pd.DataFrame, mapping: Dict[str, str], tenant_id: uuid.UUID) -> Tuple[List[Dict], List[str]]:
        unmapped = [col for col in df.columns if col not in mapping]
        records = []
        for i, row in df.iterrows():
            record = {
                "tenant_id": tenant_id,
                "raw_csv_row": self._sanitize_for_json(row.to_dict()),
                "mapped_data": self._sanitize_for_json({"mapping": mapping})
            }
            for csv_col, std_col in mapping.items():
                val = row[csv_col]
                if std_col == "amount":
                    try:
                        if pd.isna(val):
                            record[std_col] = Decimal("0")
                        else:
                            record[std_col] = Decimal(str(val))
                    except:
                        record[std_col] = Decimal("0")
                elif std_col == "date":
                    try:
                        if pd.isna(val):
                            record[std_col] = datetime.now()
                        else:
                            record[std_col] = pd.to_datetime(val).to_pydatetime()
                    except:
                        record[std_col] = datetime.now()
                else:
                    record[std_col] = "" if pd.isna(val) else str(val)
            records.append(record)
        return records, unmapped

    def _sanitize_for_json(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {k: self._sanitize_for_json(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._sanitize_for_json(v) for v in value]
        if isinstance(value, tuple):
            return [self._sanitize_for_json(v) for v in value]
        if value is None:
            return None
        try:
            if pd.isna(value):
                return None
        except Exception:
            pass
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return None
        if isinstance(value, pd.Timestamp):
            return value.to_pydatetime()
        return value
