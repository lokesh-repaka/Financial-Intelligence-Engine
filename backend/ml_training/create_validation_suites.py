import great_expectations as gx
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))
from app.core.ml.constants import FEATURE_COLUMNS

def create_suites():
    context = gx.get_context(project_root_dir="backend")
    
    # 1. Training Data Suite
    training_suite_name = "training_data_suite"
    suite = gx.ExpectationSuite(name=training_suite_name)
    
    # Expectations (Total: 18)
    suite.add_expectation(gx.expectations.ExpectTableColumnsToMatchOrderedList(column_list=FEATURE_COLUMNS))
    suite.add_expectation(gx.expectations.ExpectTableRowCountToBeBetween(min_value=10, max_value=10_000_000))
    
    # amount
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="amount"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="amount", min_value=0, max_value=10_000_000))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeOfType(column="amount", type_="float"))
    
    # z_score
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="z_score", mostly=0.90))
    suite.add_expectation(gx.expectations.ExpectColumnMeanToBeBetween(column="z_score", min_value=-5.0, max_value=5.0))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="z_score", min_value=-50, max_value=50))
    
    # deviation_ratio
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="deviation_ratio", mostly=0.90))
    suite.add_expectation(gx.expectations.ExpectColumnMeanToBeBetween(column="deviation_ratio", min_value=-5.0, max_value=5.0))
    
    # amount_vs_user_avg
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="amount_vs_user_avg", mostly=0.90))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="amount_vs_user_avg", min_value=0, max_value=1000))
    
    # is_weekend
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeInSet(column="is_weekend", value_set=[0, 1]))
    suite.add_expectation(gx.expectations.ExpectColumnMeanToBeBetween(column="is_weekend", min_value=0.0, max_value=0.5))
    
    # day_of_week
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="day_of_week", min_value=0, max_value=6))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="day_of_week"))
    
    # txn_count_last_24h
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="txn_count_last_24h", min_value=0, max_value=2000))
    suite.add_expectation(gx.expectations.ExpectColumnMeanToBeBetween(column="txn_count_last_24h", min_value=0, max_value=100))

    context.suites.add_or_update(suite)
    print(f"Created expectation suite: {training_suite_name}")

    # 2. Inference Data Suite (Total: 12)
    inference_suite_name = "inference_data_suite"
    suite = gx.ExpectationSuite(name=inference_suite_name)
    
    suite.add_expectation(gx.expectations.ExpectTableColumnsToMatchOrderedList(column_list=FEATURE_COLUMNS))
    
    # amount
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="amount"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="amount", min_value=0))
    
    # z_score
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="z_score", min_value=-20, max_value=20))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="z_score"))
    
    # deviation_ratio
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="deviation_ratio", min_value=-20, max_value=20))
    
    # amount_vs_user_avg
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="amount_vs_user_avg", min_value=0, max_value=1000))
    
    # day_of_week
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="day_of_week", min_value=0, max_value=6))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="day_of_week"))
    
    # is_weekend
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeInSet(column="is_weekend", value_set=[0, 1]))
    
    # txn_count_last_24h
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="txn_count_last_24h", min_value=0, max_value=2000))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="txn_count_last_24h"))

    context.suites.add_or_update(suite)
    print(f"Created expectation suite: {inference_suite_name}")

if __name__ == "__main__":
    create_suites()
