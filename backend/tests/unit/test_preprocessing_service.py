import pytest
import pandas as pd
from decimal import Decimal
from datetime import datetime
from app.services.preprocessing_service import PreprocessingService

def test_column_renaming():
    service = PreprocessingService()
    df = pd.DataFrame({
        "Amount_USD": [100.0, 200.0],
        "Txn_Date": ["2026-01-01", "2026-01-02"],
        "ID": ["T1", "T2"]
    })
    mapping = {
        "Amount_USD": "amount",
        "Txn_Date": "date",
        "ID": "transaction_id"
    }
    report = service.run(df, mapping)
    assert report.data_summary.total_rows == 2
    assert report.data_summary.valid_rows == 2
    assert report.findings[0].step == "column_renaming"

def test_amount_cleaning():
    service = PreprocessingService()
    df = pd.DataFrame({
        "transaction_id": ["T1", "T2", "T3", "T4"],
        "date": ["2026-01-01", "2026-01-01", "2026-01-01", "2026-01-01"],
        "amount": ["$1,234.56", "1.234,56", "(100.00)", "invalid"]
    })
    mapping = {"transaction_id": "transaction_id", "date": "date", "amount": "amount"}
    report = service.run(df, mapping)
    
    assert report.data_summary.valid_rows == 3
    assert report.data_summary.excluded_rows == 1 # "invalid" is excluded
    
    # Check cleaned values in preview (preview_rows are sorted by original index typically)
    preview = report.preview_rows
    assert preview[0]["amount"] == 1234.56
    assert preview[1]["amount"] == 1234.56
    assert preview[2]["amount"] == -100.0

def test_date_parsing():
    service = PreprocessingService()
    df = pd.DataFrame({
        "transaction_id": ["T1", "T2", "T3"],
        "amount": [10, 20, 30],
        "date": ["2026-03-18", "18/03/2026", "invalid-date"]
    })
    mapping = {"transaction_id": "transaction_id", "amount": "amount", "date": "date"}
    report = service.run(df, mapping)
    
    assert report.data_summary.valid_rows == 2
    assert report.data_summary.excluded_rows == 1

def test_duplicate_detection():
    service = PreprocessingService()
    df = pd.DataFrame({
        "transaction_id": ["T1", "T1", "T2"],
        "amount": [100, 100, 200],
        "date": ["2026-01-01", "2026-01-01", "2026-01-01"]
    })
    mapping = {"transaction_id": "transaction_id", "amount": "amount", "date": "date"}
    report = service.run(df, mapping)
    
    assert report.data_summary.valid_rows == 2
    assert report.data_summary.excluded_rows == 1
    assert "Duplicate transaction_id" in report.excluded_rows[0]["_exclusion_reason"]
