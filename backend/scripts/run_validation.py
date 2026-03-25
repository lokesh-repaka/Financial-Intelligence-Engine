import pandas as pd
import asyncio
import httpx
from uuid import UUID
import json
import time

async def run_validation_suite():
    """
    1. Ingests the EBS synthetic dataset.
    2. Triggers the full analysis pipeline.
    3. Prints performance summary.
    """
    print("🚀 Starting End-to-End Validation Suite (GAP-10.4)...")
    
    # Configuration
    API_BASE = "http://localhost:8000/api/v1"
    # Note: Using the temporary test tenant ID from dependencies.py
    TENANT_ID = "7ff52b37-c991-4ac7-a9d1-0905220c8b5c"
    
    # 1. Load Data
    df = pd.read_csv("ml_training/ebs_synthetic_dataset.csv")
    print(f"Loaded {len(df)} synthetic records.")

    # 2. Upload Data
    # In a real test, we'd call the upload API. 
    # For this script, we'll assume the data needs to be in the DB.
    # We'll use a direct DB insert for speed in this validation script.
    from app.infrastructure.database.session import AsyncSessionLocal
    from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
    
    async with AsyncSessionLocal() as db:
        repo = PostgresTransactionRepo(db)
        records = []
        for _, row in df.iterrows():
            records.append({
                "transaction_id": row["invoice_id"],
                "amount": row["amount"],
                "date": row["date"],
                "user_id": row["user_id"],
                "vendor_id": row["vendor_id"],
                "transaction_type": "invoice",
                "tenant_id": UUID(TENANT_ID),
                "metadata_json": {"pay_group": row["pay_group"]}
            })
        
        print(f"Ingesting {len(records)} records into DB...")
        count = await repo.bulk_insert(records)
        await db.commit()
        print(f"Successfully ingested {count} records.")

    # 3. Trigger Pipeline
    print("Triggering Analysis Pipeline...")
    async with httpx.AsyncClient(timeout=300.0) as client:
        # Note: In our current setup, we might need a real API key or bypass
        response = await client.post(f"{API_BASE}/pipeline/run")
        if response.status_code == 200:
            print("Pipeline started successfully.")
            task_id = response.json().get("task_id")
            
            # Poll for completion
            while True:
                status_res = await client.get(f"{API_BASE}/pipeline/status/{task_id}")
                status_data = status_res.json()
                state = status_data.get("status")
                print(f"Pipeline Status: {state} ({status_data.get('progress', 0)}%)")
                
                if state in ["SUCCESS", "FAILURE"]:
                    break
                await asyncio.sleep(5)
        else:
            print(f"Failed to trigger pipeline: {response.text}")

    print("\n✅ Validation Suite Complete.")

if __name__ == "__main__":
    asyncio.run(run_validation_suite())
