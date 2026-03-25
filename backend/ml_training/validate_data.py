"""
Standalone data validation script for MLOps pipeline.
Usage: python ml_training/validate_data.py --data-path <PATH>
"""
import argparse
import pandas as pd
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))
from app.services.data_validation_service import DataValidationService

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-path", default="ml_training/data/transactions_training.csv")
    args = parser.parse_args()

    if not os.path.exists(args.data_path):
        print(f"Data file not found: {args.data_path}")
        sys.exit(1)

    df = pd.read_csv(args.data_path)
    validator = DataValidationService(project_root="backend")
    
    print(f"Validating {len(df)} rows from {args.data_path}...")
    result = validator.validate_training_data(df)
    
    if result.severity == "critical":
        print("CRITICAL VALIDATION ERRORS FOUND:")
        for f in result.failures:
            print(f"  ✗ {f}")
        sys.exit(1)
    
    if result.severity == "warning":
        print("Validation warnings (continuing):")
        for f in result.failures:
            print(f"  ! {f}")
    else:
        print("Data validation passed successfully.")

if __name__ == "__main__":
    main()
