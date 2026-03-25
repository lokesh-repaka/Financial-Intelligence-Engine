"""
Export transaction data for training.
Run this before training to create a versioned snapshot.

Usage: python ml_training/export_training_data.py --tenant-id <UUID> --output-path <PATH>
"""
import argparse
import pandas as pd
import os
import sys
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

# Add backend to path
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.domain.models.transaction import Transaction
from app.domain.models.feature import Feature
from app.domain.models.anomaly import Anomaly
from app.domain.models.anomaly_feedback import AnomalyFeedback

def export_training_data(tenant_id: str, output_path: str):
    print(f"Exporting training data for tenant {tenant_id}...")
    
    # Convert asyncpg URL to psycopg2
    sync_url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
    engine = create_engine(sync_url)
    
    with Session(engine) as session:
        # Query: Join Transactions, Features, and AnomalyFeedback (F26 integration)
        # We want to export features and use feedback as labels if available
        query = text("""
            SELECT 
                t.amount,
                f.z_score,
                f.deviation_ratio,
                f.amount_vs_user_avg,
                f.txn_count_last_24h,
                f.freq_ratio,
                f.day_of_week,
                f.is_weekend,
                af.feedback_type
            FROM transactions t
            JOIN features f ON t.id = f.transaction_id
            LEFT JOIN anomalies a ON t.id = a.transaction_id
            LEFT JOIN anomaly_feedback af ON a.id = af.anomaly_id
            WHERE t.tenant_id = :tid
        """)
        
        df = pd.read_sql(query, engine, params={"tid": tenant_id})
        
        if df.empty:
            print("No data found for this tenant.")
            return False

        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        df.to_csv(output_path, index=False)
        print(f"Exported {len(df)} rows to {output_path}")
        return True

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant-id", default="00000000-0000-0000-0000-000000000000", help="Tenant ID to export data for")
    parser.add_argument("--output-path", default="ml_training/data/transactions_training.csv", help="Path to save the CSV")
    args = parser.parse_args()
    
    export_training_data(args.tenant_id, args.output_path)
