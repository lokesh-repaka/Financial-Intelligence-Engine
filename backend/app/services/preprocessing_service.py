import pandas as pd
import numpy as np
import re
import json
import logging
from typing import Dict, List, Any, Tuple, Optional
from decimal import Decimal, InvalidOperation
from datetime import datetime
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

class PreprocessingFinding(BaseModel):
    step: str           # "duplicate_removal" | "amount_cleaning" | "date_parsing" etc.
    severity: str       # "info" | "warning" | "error"
    message: str        # human-readable description
    affected_rows: int  # how many rows this finding applies to
    action_taken: str   # "removed" | "filled" | "flagged" | "standardized"

class DataSummary(BaseModel):
    total_rows: int
    valid_rows: int             # rows that will be saved
    excluded_rows: int          # rows with critical missing fields
    flagged_rows: int           # rows that need user review
    date_range_start: Optional[datetime] = None
    date_range_end: Optional[datetime] = None
    total_amount: Decimal = Decimal("0")
    average_amount: Decimal = Decimal("0")
    min_amount: Decimal = Decimal("0")
    max_amount: Decimal = Decimal("0")
    unique_users: int = 0
    unique_vendors: int = 0
    unique_accounts: int = 0
    transaction_type_breakdown: Dict[str, int] = {}

class PreprocessingReport(BaseModel):
    session_id: Optional[str] = None
    original_row_count: int
    processed_row_count: int
    excluded_row_count: int
    flagged_row_count: int
    column_mapping: Dict[str, str]
    findings: List[PreprocessingFinding] = []
    data_summary: DataSummary
    preview_rows: List[Dict[str, Any]] = []
    flagged_rows: List[Dict[str, Any]] = []
    excluded_rows: List[Dict[str, Any]] = []
    can_proceed: bool = True

class PreprocessingService:
    DATE_FORMATS_TO_TRY = [
        "%Y-%m-%d",           # 2026-03-18 (ISO)
        "%Y-%m-%dT%H:%M:%S",  # 2026-03-18T14:30:00 (ISO with time)
        "%Y-%m-%d %H:%M:%S",  # 2026-03-18 14:30:00
        "%d/%m/%Y",           # 18/03/2026 (UK/India format)
        "%m/%d/%Y",           # 03/18/2026 (US format)
        "%d-%m-%Y",           # 18-03-2026
        "%d %b %Y",           # 18 Mar 2026
        "%d %B %Y",           # 18 March 2026
        "%b %d, %Y",          # Mar 18, 2026
        "%Y%m%d",             # 20260318 (compact)
        "%d.%m.%Y",           # 18.03.2026 (German format)
    ]

    TRANSACTION_TYPE_MAPPING = {
        "CREDIT": "CREDIT", "CR": "CREDIT", "C": "CREDIT",
        "DEPOSIT": "CREDIT", "DEP": "CREDIT", "INCOMING": "CREDIT",
        "RECEIPT": "CREDIT",
        "DEBIT": "DEBIT", "DR": "DEBIT", "D": "DEBIT",
        "WITHDRAWAL": "DEBIT", "WD": "DEBIT", "PAYMENT": "DEBIT",
        "OUTGOING": "DEBIT",
        "TRANSFER": "TRANSFER", "TRF": "TRANSFER", "TXF": "TRANSFER",
        "REFUND": "REFUND", "REVERSAL": "REFUND", "REV": "REFUND",
        "FEE": "FEE", "CHARGE": "FEE", "SERVICE CHARGE": "FEE",
    }

    def run(self, df: pd.DataFrame, mapping: Dict[str, str]) -> Tuple[pd.DataFrame, PreprocessingReport]:
        original_row_count = len(df)
        findings = []
        
        # 1. Rename Columns
        df_working = df.rename(columns=mapping).copy() # Use copy to avoid warnings
        mapped_cols = list(mapping.values())
        findings.append(PreprocessingFinding(
            step="column_renaming",
            severity="info",
            message=f"Renamed {len(mapping)} columns to standard schema",
            affected_rows=len(mapping),
            action_taken="renamed"
        ))

        # Ensure all standard columns exist in df_working
        std_cols = ["transaction_id", "amount", "date", "user_id", "account_id", "vendor_id", "transaction_type"]
        for col in std_cols:
            if col not in df_working.columns:
                df_working[col] = np.nan
            # Ensure columns that might be filled with strings later are object type to avoid FutureWarning
            df_working[col] = df_working[col].astype(object)

        df_working["_is_excluded"] = False
        df_working["_exclusion_reason"] = ""
        df_working["_is_flagged"] = False
        df_working["_flag_reason"] = ""

        # 2. Duplicate Detection
        # Exact duplicates on transaction_id
        if "transaction_id" in df_working.columns:
            # First, strip whitespace for better matching
            df_working["transaction_id"] = df_working["transaction_id"].astype(str).str.strip().replace("nan", np.nan)
            
            mask_duplicates = df_working.duplicated(subset=["transaction_id"], keep="first") & df_working["transaction_id"].notna()
            duplicate_count = mask_duplicates.sum()
            if duplicate_count > 0:
                df_working.loc[mask_duplicates, "_is_excluded"] = True
                df_working.loc[mask_duplicates, "_exclusion_reason"] = "Duplicate transaction_id"
                findings.append(PreprocessingFinding(
                    step="duplicate_removal",
                    severity="warning",
                    message=f"Found {duplicate_count} duplicate transaction_id rows",
                    affected_rows=int(duplicate_count),
                    action_taken="excluded"
                ))

        # Near duplicates (same amount + date + user_id within 60s) - simplified for CSV (date comparison)
        # We'll flag these instead of excluding
        # TODO: Implement more robust near-duplicate detection if date parsing succeeds

        # 3. Missing Value Handling & Critical Field Check
        critical_cols = ["transaction_id", "amount", "date"]
        for col in critical_cols:
            # Improved missing detection: check for actual NaN, None, or empty/whitespace strings
            mask_missing = (
                df_working[col].isna() | 
                (df_working[col].astype(str).str.strip().isin(['', 'nan', 'None', 'NULL', 'None']))
            ) & ~df_working["_is_excluded"]
            
            missing_count = mask_missing.sum()
            if missing_count > 0:
                df_working.loc[mask_missing, "_is_excluded"] = True
                df_working.loc[mask_missing, "_exclusion_reason"] += f"Missing {col}. "
                findings.append(PreprocessingFinding(
                    step="missing_values",
                    severity="error",
                    message=f"{missing_count} rows missing critical field: {col}",
                    affected_rows=int(missing_count),
                    action_taken="excluded"
                ))

        # Fill non-critical missing fields
        optional_fills = {
            "user_id": "UNKNOWN",
            "account_id": "UNKNOWN",
            "vendor_id": "UNKNOWN",
            "transaction_type": "UNCLASSIFIED"
        }
        for col, fill_val in optional_fills.items():
            mask_missing = df_working[col].isna() & ~df_working["_is_excluded"]
            missing_count = mask_missing.sum()
            if missing_count > 0:
                df_working.loc[mask_missing, col] = fill_val
                findings.append(PreprocessingFinding(
                    step="missing_values",
                    severity="warning",
                    message=f"{missing_count} rows missing {col} - filled with '{fill_val}'",
                    affected_rows=int(missing_count),
                    action_taken="filled"
                ))

        # 4. Amount Cleaning
        cleaned_amounts = 0
        euro_formats = 0
        accounting_negatives = 0
        
        def clean_amount(val: Any) -> Tuple[Optional[Decimal], List[str]]:
            if pd.isna(val) or val == "": return None, []
            if isinstance(val, (int, float, Decimal)): return Decimal(str(val)), []
            
            cleaned = str(val).strip()
            actions = []
            
            # Detect accounting negatives: (1234.56) -> -1234.56
            if cleaned.startswith('(') and cleaned.endswith(')'):
                cleaned = '-' + cleaned[1:-1]
                actions.append("accounting_negative")
            
            # Remove currency symbols
            if re.search(r'[£€$¥₹₩]', cleaned):
                cleaned = re.sub(r'[£€$¥₹₩]', '', cleaned)
                actions.append("currency_symbol")
                
            # Detect European format: 1.234,56
            if re.search(r'\d{1,3}(\.\d{3})+,\d{2}$', cleaned):
                cleaned = cleaned.replace('.', '').replace(',', '.')
                actions.append("euro_format")
            else:
                # Remove US thousand separators
                if ',' in cleaned:
                    cleaned = cleaned.replace(',', '')
                    actions.append("us_separator")
            
            try:
                return Decimal(cleaned), actions
            except (InvalidOperation, ValueError):
                return None, ["error"]

        amount_errors = 0
        for idx, row in df_working.iterrows():
            if row["_is_excluded"]: continue
            val, actions = clean_amount(row["amount"])
            if "error" in actions or val is None:
                df_working.at[idx, "_is_excluded"] = True
                df_working.at[idx, "_exclusion_reason"] += "Invalid amount format. "
                amount_errors += 1
            else:
                df_working.at[idx, "amount"] = val
                if "currency_symbol" in actions: cleaned_amounts += 1
                if "euro_format" in actions: euro_formats += 1
                if "accounting_negative" in actions: accounting_negatives += 1

        if cleaned_amounts > 0:
            findings.append(PreprocessingFinding(step="amount_cleaning", severity="info", message=f"Cleaned currency symbols from {cleaned_amounts} rows", affected_rows=cleaned_amounts, action_taken="standardized"))
        if euro_formats > 0:
            findings.append(PreprocessingFinding(step="amount_cleaning", severity="info", message=f"Converted {euro_formats} European-format amounts", affected_rows=euro_formats, action_taken="standardized"))
        if accounting_negatives > 0:
            findings.append(PreprocessingFinding(step="amount_cleaning", severity="info", message=f"Converted {accounting_negatives} accounting-format negatives", affected_rows=accounting_negatives, action_taken="standardized"))
        if amount_errors > 0:
            findings.append(PreprocessingFinding(step="amount_cleaning", severity="error", message=f"Found {amount_errors} invalid amount values", affected_rows=amount_errors, action_taken="excluded"))

        # 4c. Outlier amount detection (statistical)
        # Only process rows that aren't already excluded and have numeric amounts
        valid_numeric_mask = (~df_working["_is_excluded"]) & (df_working["amount"].apply(lambda x: isinstance(x, (int, float, Decimal))))
        valid_amounts = df_working.loc[valid_numeric_mask, "amount"].astype(float)
        
        if not valid_amounts.empty:
            mean_amt = valid_amounts.mean()
            std_amt = valid_amounts.std()
            if std_amt > 0:
                threshold = float(mean_amt + (5 * std_amt))
                # Only check threshold on valid_amounts to avoid converting the entire column which may contain strings
                outliers_idx = valid_amounts[valid_amounts > threshold].index
                
                if len(outliers_idx) > 0:
                    df_working.loc[outliers_idx, "_is_flagged"] = True
                    df_working.loc[outliers_idx, "_flag_reason"] += "Extreme outlier (>5σ). "
                    findings.append(PreprocessingFinding(step="outlier_detection", severity="warning", message=f"Found {len(outliers_idx)} extreme outlier amounts", affected_rows=len(outliers_idx), action_taken="flagged"))

        # 5. Date Parsing
        date_errors = 0
        date_successes = 0
        
        def parse_date(val: Any) -> Optional[datetime]:
            if pd.isna(val) or val == "": return None
            if isinstance(val, datetime): return val
            if isinstance(val, pd.Timestamp): return val.to_pydatetime()
            
            str_val = str(val).strip()
            for fmt in self.DATE_FORMATS_TO_TRY:
                try:
                    return datetime.strptime(str_val, fmt)
                except ValueError:
                    continue
            return None

        for idx, row in df_working.iterrows():
            if row["_is_excluded"]: continue
            parsed_date = parse_date(row["date"])
            if parsed_date is None:
                df_working.at[idx, "_is_excluded"] = True
                df_working.at[idx, "_exclusion_reason"] += "Unparseable date. "
                date_errors += 1
            else:
                df_working.at[idx, "date"] = parsed_date
                date_successes += 1
                # 5c. Future date detection
                if parsed_date > datetime.now():
                    df_working.at[idx, "_is_flagged"] = True
                    df_working.at[idx, "_flag_reason"] += "Future date detected. "
                # 5d. Old date detection
                if parsed_date.year < 2000:
                    df_working.at[idx, "_is_flagged"] = True
                    df_working.at[idx, "_flag_reason"] += "Unusually old date (pre-2000). "

        if date_errors > 0:
            findings.append(PreprocessingFinding(step="date_parsing", severity="error", message=f"Failed to parse {date_errors} dates", affected_rows=date_errors, action_taken="excluded"))
        if date_successes > 0:
            findings.append(PreprocessingFinding(step="date_parsing", severity="info", message=f"Parsed {date_successes} dates successfully", affected_rows=date_successes, action_taken="standardized"))

        # 6. Text Field Cleaning
        text_cols = ["user_id", "account_id", "vendor_id", "transaction_type"]
        for col in text_cols:
            df_working[col] = df_working[col].astype(str).str.strip().replace("nan", "UNKNOWN")

        # 7. Transaction Type Standardization
        def standardize_type(val: str) -> str:
            norm = val.upper().strip()
            return self.TRANSACTION_TYPE_MAPPING.get(norm, norm)
        
        df_working["transaction_type"] = df_working["transaction_type"].apply(standardize_type)

        # 8. Statistical Summary
        valid_df = df_working[~df_working["_is_excluded"]]
        excluded_df = df_working[df_working["_is_excluded"]]
        flagged_df = df_working[(~df_working["_is_excluded"]) & (df_working["_is_flagged"])]

        summary = DataSummary(
            total_rows=original_row_count,
            valid_rows=len(valid_df),
            excluded_rows=len(excluded_df),
            flagged_rows=len(flagged_df)
        )

        if not valid_df.empty:
            summary.date_range_start = valid_df["date"].min()
            summary.date_range_end = valid_df["date"].max()
            summary.total_amount = Decimal(str(valid_df["amount"].sum()))
            summary.average_amount = Decimal(str(valid_df["amount"].mean()))
            summary.min_amount = Decimal(str(valid_df["amount"].min()))
            summary.max_amount = Decimal(str(valid_df["amount"].max()))
            summary.unique_users = valid_df["user_id"].nunique()
            summary.unique_vendors = valid_df["vendor_id"].nunique()
            summary.unique_accounts = valid_df["account_id"].nunique()
            summary.transaction_type_breakdown = valid_df["transaction_type"].value_counts().to_dict()

        # Build final report
        report = PreprocessingReport(
            original_row_count=original_row_count,
            processed_row_count=len(valid_df),
            excluded_row_count=len(excluded_df),
            flagged_row_count=len(flagged_df),
            column_mapping=mapping,
            findings=findings,
            data_summary=summary,
            can_proceed=len(valid_df) > 0
        )

        # Previews
        report.preview_rows = self._prepare_preview(valid_df.head(50))
        report.flagged_rows = self._prepare_preview(flagged_df.head(50))
        report.excluded_rows = self._prepare_preview(excluded_df.head(50))

        return df_working, report

    def _prepare_preview(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        if df.empty: return []
        # Convert Decimals and datetimes for JSON serialization
        preview = []
        for _, row in df.iterrows():
            item = row.to_dict()
            for k, v in item.items():
                if isinstance(v, Decimal):
                    item[k] = float(v)
                elif isinstance(v, datetime):
                    item[k] = v.isoformat()
                elif pd.isna(v):
                    item[k] = None
            preview.append(item)
        return preview
