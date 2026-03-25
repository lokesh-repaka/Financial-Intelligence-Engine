import pandas as pd
from prophet import Prophet
import joblib
import os
import logging
import asyncio
import mlflow
from sqlalchemy import text
from app.infrastructure.database.session import AsyncSessionLocal

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def train_prophet_models():
    """
    Prophet models are typically trained per-entity (user or vendor).
    This script demonstrates fitting and caching Prophet models for the most active users.
    """
    logger.info("🚀 Starting Prophet model training/validation with MLflow...")
    
    # MLflow Setup
    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment("Prophet_Trend_Detection")

    # 1. Ensure artifacts directory exists
    artifacts_dir = "ml_training/artifacts/prophet"
    os.makedirs(artifacts_dir, exist_ok=True)

    async with AsyncSessionLocal() as db:
        try:
            # 2. Fetch transaction history grouped by user
            query = text("""
                SELECT user_id, date as ds, amount as y 
                FROM transactions 
                WHERE user_id IN (
                    SELECT user_id FROM transactions 
                    GROUP BY user_id HAVING COUNT(*) >= 10
                )
                ORDER BY user_id, date ASC
            """)
            
            result = await db.execute(query)
            df = pd.DataFrame(result.all(), columns=['user_id', 'ds', 'y'])
            
            if df.empty:
                logger.warning("⚠️ No users found with sufficient history (>= 10 txns) for Prophet training.")
                return

            with mlflow.start_run():
                users = df['user_id'].unique()
                logger.info(f"📈 Found {len(users)} users eligible for Prophet trend modeling.")
                mlflow.log_param("eligible_users_count", len(users))

                for user_id in users:
                    user_df = df[df['user_id'] == user_id][['ds', 'y']].copy()
                    user_df['ds'] = pd.to_datetime(user_df['ds']).dt.tz_localize(None)
                    
                    logger.info(f"🧵 Fitting model for user: {user_id} ({len(user_df)} records)")
                    
                    m = Prophet(
                        yearly_seasonality=False,
                        weekly_seasonality=True,
                        daily_seasonality=False,
                        uncertainty_samples=500
                    )
                    
                    m.fit(user_df)
                    
                    # 4. Persist model
                    model_path = os.path.join(artifacts_dir, f"{user_id}.joblib")
                    joblib.dump(m, model_path)
                    # We log one artifact for the summary or could log all, but usually per-user is too many for MLflow UI
                    # We'll just log the count as a metric
                
                mlflow.log_metric("total_models_trained", len(users))
                logger.info(f"✅ Successfully trained and saved {len(users)} Prophet models.")

        except Exception as e:
            logger.error(f"❌ Prophet training failed: {str(e)}")

if __name__ == "__main__":
    asyncio.run(train_prophet_models())
