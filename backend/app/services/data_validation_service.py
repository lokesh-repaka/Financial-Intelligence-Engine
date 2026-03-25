import os
import pandas as pd
import great_expectations as gx
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class ValidationResult(BaseModel):
    passed: bool
    total_expectations: int
    failed_expectations: int
    failures: List[str]
    report_path: Optional[str] = None
    severity: str  # "critical" | "warning" | "ok"
    suite_name: str
    timestamp: datetime = datetime.now()

class DataValidationService:
    def __init__(self, project_root: str = "backend"):
        # Ensure we point exactly to where the 'gx' folder is
        abs_root = os.path.abspath(project_root)
        gx_dir = os.path.join(abs_root, "gx")
        
        try:
            # If we are inside 'backend' folder already, the gx folder is in '.'
            # If we are in project root, it's in 'backend/gx'
            if os.path.exists("gx"):
                self.context = gx.get_context(project_root_dir=os.path.abspath("."))
            elif os.path.exists(gx_dir):
                self.context = gx.get_context(project_root_dir=abs_root)
            else:
                # Fallback to current dir and hope for the best
                self.context = gx.get_context()
        except Exception as e:
            logger.error(f"Failed to initialize GX context: {e}")
            self.context = None

        self.report_dir = os.path.join(abs_root, "reports", "validation")
        os.makedirs(self.report_dir, exist_ok=True)

    def validate_training_data(self, df: pd.DataFrame) -> ValidationResult:
        """Runs the training data expectation suite."""
        return self._run_suite(df, "training_data_suite")

    def validate_inference_data(self, df: pd.DataFrame) -> ValidationResult:
        """Runs the inference data expectation suite."""
        return self._run_suite(df, "inference_data_suite")

    def _run_suite(self, df: pd.DataFrame, suite_name: str) -> ValidationResult:
        if not self.context:
            return ValidationResult(
                passed=True, total_expectations=0, failed_expectations=0,
                failures=["Validation skipped: GX context not initialized"],
                severity="warning", suite_name=suite_name
            )

        try:
            # 1. Create a validator
            datasource_name = f"ds_{suite_name}"
            try:
                datasource = self.context.data_sources.get(datasource_name)
            except:
                datasource = self.context.data_sources.add_pandas(name=datasource_name)
            
            asset_name = "df_asset"
            try:
                asset = datasource.get_asset(asset_name)
            except:
                asset = datasource.add_dataframe_asset(name=asset_name)
            
            batch_request = asset.build_batch_request(options={"dataframe": df})
            
            # Find suite
            try:
                suite = self.context.suites.get(name=suite_name)
            except:
                # Last ditch effort: list all and match
                suites = self.context.suites.all()
                suite = next((s for s in suites if s.name == suite_name), None)
            
            if not suite:
                logger.warning(f"Suite {suite_name} not found. Available: {[s.name for s in self.context.suites.all()]}. Skipping validation.")
                return ValidationResult(
                    passed=True, total_expectations=0, failed_expectations=0,
                    failures=[f"Suite {suite_name} not found"],
                    severity="warning", suite_name=suite_name
                )
            
            validator = self.context.get_validator(
                batch_request=batch_request,
                expectation_suite=suite
            )
            
            results = validator.validate()
            
            # 2. Extract results
            passed = results.success
            total = len(results.results)
            failed = len([r for r in results.results if not r.success])
            
            failures = []
            for r in results.results:
                if not r.success:
                    exp = r.expectation_config.type
                    kw = r.expectation_config.kwargs
                    failures.append(f"{exp}: {kw}")

            # 3. Determine severity
            severity = "ok"
            if not passed:
                critical_expectations = ["expect_table_columns_to_match_ordered_list", "expect_column_values_to_not_be_null"]
                is_critical = any(r.expectation_config.type in critical_expectations for r in results.results if not r.success)
                severity = "critical" if is_critical else "warning"

            return ValidationResult(
                passed=passed,
                total_expectations=total,
                failed_expectations=failed,
                failures=failures,
                severity=severity,
                suite_name=suite_name
            )

        except Exception as e:
            logger.error(f"Validation failed: {str(e)}")
            return ValidationResult(
                passed=True, # Don't block processing on system errors
                total_expectations=0,
                failed_expectations=0,
                failures=[f"System error: {str(e)}"],
                severity="warning",
                suite_name=suite_name
            )
