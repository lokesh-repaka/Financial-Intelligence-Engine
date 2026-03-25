import pytest
import pandas as pd
import numpy as np
from app.services.data_validation_service import DataValidationService
from app.core.ml.constants import FEATURE_COLUMNS

@pytest.fixture
def validation_service():
    return DataValidationService(project_root=".")

@pytest.fixture
def valid_df():
    # Start with zeros for all feature columns
    data = {col: np.zeros(100) for col in FEATURE_COLUMNS}
    
    # amount: 0 to 1,000,000
    data["amount"] = np.random.uniform(10, 5000, 100)
    
    # z_score: -5 to 5 (expectation is -5 to 5 mean, and -50 to 50 values)
    data["z_score"] = np.random.uniform(-2, 2, 100)
    
    # deviation_ratio: -5 to 5
    data["deviation_ratio"] = np.random.uniform(-2, 2, 100)
    
    # amount_vs_user_avg: 0 to 1000
    data["amount_vs_user_avg"] = np.random.uniform(0.1, 10, 100)
    
    # freq_ratio: no specific expectation but GE might check nulls
    data["freq_ratio"] = np.random.uniform(0.1, 5, 100)
    
    # is_weekend: 0 or 1 (mean between 0.0 and 0.5)
    data["is_weekend"] = np.random.choice([0, 1], 100, p=[0.7, 0.3])
    
    # day_of_week: 0 to 6
    data["day_of_week"] = np.random.choice(range(7), 100)
    
    # txn_count_last_24h: 0 to 2000 (mean between 0 and 100)
    data["txn_count_last_24h"] = np.random.choice(range(50), 100)
    
    return pd.DataFrame(data)

def test_validate_training_data_success(validation_service, valid_df):
    result = validation_service.validate_training_data(valid_df)
    if not result.passed:
        print(f"Validation failures: {result.failures}")
    assert result.passed is True
    assert result.severity == "ok"

def test_validate_training_data_missing_column(validation_service, valid_df):
    invalid_df = valid_df.drop(columns=["amount"])
    result = validation_service.validate_training_data(invalid_df)
    assert result.passed is False
    assert result.severity == "critical"
    assert any("expect_table_columns_to_match_ordered_list" in f for f in result.failures)

def test_validate_inference_data_nulls(validation_service, valid_df):
    invalid_df = valid_df.copy()
    invalid_df.loc[0, "amount"] = np.nan
    result = validation_service.validate_inference_data(invalid_df)
    assert result.passed is False
    assert result.severity == "critical"
