import asyncio
import time
import sys
import logging
from uuid import UUID

from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
from app.infrastructure.database.repositories.feature_repo import PostgresFeatureRepo
from app.services.feature_pipeline import FeaturePipeline

# Enable basic logging to catch hidden database errors
logging.basicConfig(level=logging.INFO, stream=sys.stdout)

TENANT_ID = UUID('fd359e59-b3bd-4ab4-a94a-fc22f2a6c748')

async def test():
    print("\n========== STARTING PIPELINE TEST ==========")
    try:
        print("[TEST] Connecting to Database...")
        async with AsyncSessionLocal() as session:
            print("[TEST] Database connection successful.")
            
            txn_repo = PostgresTransactionRepo(session)
            feature_repo = PostgresFeatureRepo(session)
            
            print("[TEST] Creating FeaturePipeline...")
            pipeline = FeaturePipeline(txn_repo, feature_repo)
            
            print(f"[TEST] Calling pipeline.run({TENANT_ID})...")
            start_time = time.time()
            
            # Running the pipeline
            result = await pipeline.run(TENANT_ID)
            
            elapsed = time.time() - start_time
            print(f"\n========== TEST COMPLETED in {elapsed:.2f}s ==========")
            print(f"Result: {result}")

    except Exception as e:
        print(f"\n[TEST] !!! FATAL ERROR !!!")
        print(f"Error details: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test())
