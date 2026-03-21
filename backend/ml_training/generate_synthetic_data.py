import asyncio
import random
import uuid
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy import select, insert, delete
from sqlalchemy.ext.asyncio import AsyncSession
import os
import sys

# Add the backend directory to sys.path
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))

from app.infrastructure.database.session import AsyncSessionLocal
from app.domain.models.tenant import Tenant
from app.domain.models.transaction import Transaction
from app.domain.models.feature import Feature
from app.services.feature_pipeline import FeaturePipeline
from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
from app.infrastructure.database.repositories.feature_repo import PostgresFeatureRepo

async def generate_data(num_users=20, txns_per_user=250):
    async with AsyncSessionLocal() as session:
        # 1. Create or get a test tenant
        result = await session.execute(select(Tenant).where(Tenant.name == "Test Corp"))
        tenant = result.scalar_one_or_none()
        
        if not tenant:
            tenant = Tenant(
                id=uuid.uuid4(),
                name="Test Corp",
                api_key=f"test_key_{uuid.uuid4().hex[:8]}",
                is_active=True
            )
            session.add(tenant)
            await session.commit()
            await session.refresh(tenant)
            print(f"Created tenant: {tenant.name} ({tenant.id})")
        else:
            print(f"Using existing tenant: {tenant.name} ({tenant.id})")
            # Optional: clear existing data for this tenant to start fresh
            # await session.execute(delete(Feature).where(Feature.transaction_id.in_(
            #     select(Transaction.id).where(Transaction.tenant_id == tenant.id)
            # )))
            # await session.execute(delete(Transaction).where(Transaction.tenant_id == tenant.id))
            # await session.commit()

        # 2. Generate Users and Transactions
        transactions = []
        user_ids = [f"USER_{i:03d}" for i in range(num_users)]
        vendor_ids = [f"VEND_{i:03d}" for i in range(15)]
        account_ids = [f"ACC_{i:03d}" for i in range(num_users)] # 1 account per user for simplicity
        
        base_date = datetime.now() - timedelta(days=60)
        
        print(f"Generating transactions for {num_users} users...")
        
        for i, user_id in enumerate(user_ids):
            account_id = account_ids[i]
            user_base_amount = random.uniform(50, 500)
            
            for j in range(txns_per_user):
                # Normal transaction
                date = base_date + timedelta(
                    days=random.uniform(0, 60),
                    hours=random.uniform(0, 24),
                    minutes=random.uniform(0, 60)
                )
                
                # Add some seasonality/patterns
                amount = user_base_amount * random.uniform(0.5, 1.5)
                
                # Weekend effect
                if date.weekday() >= 5:
                    amount *= 1.2
                
                # Randomly inject anomalies (approx 2%)
                is_anomaly = random.random() < 0.02
                anomaly_type = None
                
                if is_anomaly:
                    type_choice = random.choice(["spike", "frequency", "weekend_spike"])
                    if type_choice == "spike":
                        amount *= random.uniform(5, 10)
                        anomaly_type = "Large Spike"
                    elif type_choice == "frequency":
                        # We'll just generate a few more for this user on this day later or now
                        anomaly_type = "High Frequency"
                    elif type_choice == "weekend_spike":
                        if date.weekday() >= 5:
                            amount *= 8
                            anomaly_type = "Weekend Outlier"

                txn = {
                    "id": uuid.uuid4(),
                    "tenant_id": tenant.id,
                    "transaction_id": f"TXN_{user_id}_{j:04d}",
                    "amount": round(amount, 2),
                    "date": date,
                    "user_id": user_id,
                    "account_id": account_id,
                    "vendor_id": random.choice(vendor_ids),
                    "transaction_type": random.choice(["purchase", "transfer", "withdrawal", "payment"]),
                    "raw_csv_row": {"generated": True, "anomaly_type": anomaly_type} if anomaly_type else {"generated": True}
                }
                transactions.append(txn)

        # 3. Bulk Insert Transactions
        print(f"Inserting {len(transactions)} transactions...")
        # Use repository for bulk insert
        txn_repo = PostgresTransactionRepo(session)
        inserted = await txn_repo.bulk_insert(transactions)
        await session.commit()
        print(f"Successfully inserted {inserted} transactions.")

        # 4. Run Feature Pipeline
        print("Running Feature Pipeline to compute features...")
        feature_repo = PostgresFeatureRepo(session)
        pipeline = FeaturePipeline(txn_repo, feature_repo)
        
        result = await pipeline.run(tenant.id)
        await session.commit()
        print(f"Feature computation complete: {result}")

if __name__ == "__main__":
    asyncio.run(generate_data())
