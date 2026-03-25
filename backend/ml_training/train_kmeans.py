import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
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

async def train_kmeans_peer_groups():
    """
    Clusters vendors into peer groups based on transaction behavior.
    Logs metrics and model to MLflow.
    """
    logger.info("🚀 Starting K-Means peer group training with MLflow...")
    
    # MLflow Setup
    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment("KMeans_Peer_Clustering")

    # 1. Ensure artifacts directory exists
    artifacts_dir = "ml_training/artifacts/kmeans"
    os.makedirs(artifacts_dir, exist_ok=True)

    async with AsyncSessionLocal() as db:
        try:
            # 2. Fetch vendor aggregation data
            query = text("""
                SELECT 
                    vendor_id,
                    AVG(amount) as avg_amount,
                    COUNT(*) as txn_count,
                    STDDEV(amount) as std_amount
                FROM transactions 
                GROUP BY vendor_id
                HAVING COUNT(*) >= 2
            """)
            
            result = await db.execute(query)
            data = result.all()
            
            if not data:
                logger.warning("⚠️ No vendors found with sufficient history for K-Means.")
                return

            df = pd.DataFrame(data, columns=['vendor_id', 'avg_amount', 'txn_count', 'std_amount'])
            df = df.fillna(0) 

            with mlflow.start_run():
                # 3. Preprocess
                features = ['avg_amount', 'txn_count', 'std_amount']
                X = df[features]
                
                scaler = StandardScaler()
                X_scaled = scaler.fit_transform(X)

                # 4. Fit K-Means
                n_clusters = min(5, len(df))
                kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
                kmeans.fit(X_scaled)
                
                # Metrics
                inertia = float(kmeans.inertia_)
                mlflow.log_param("n_clusters", n_clusters)
                mlflow.log_param("vendor_count", len(df))
                mlflow.log_metric("inertia", inertia)

                # 5. Persist artifacts
                model_path = os.path.join(artifacts_dir, "kmeans_model.joblib")
                scaler_path = os.path.join(artifacts_dir, "kmeans_scaler.joblib")
                mapping_path = os.path.join(artifacts_dir, "vendor_clusters.joblib")
                
                joblib.dump(kmeans, model_path)
                joblib.dump(scaler, scaler_path)
                
                df['cluster_id'] = kmeans.labels_
                vendor_mapping = df.set_index('vendor_id')['cluster_id'].to_dict()
                joblib.dump(vendor_mapping, mapping_path)
                
                mlflow.log_artifact(model_path)
                mlflow.log_artifact(scaler_path)
                mlflow.log_artifact(mapping_path)

                logger.info(f"✅ Successfully clustered {len(df)} vendors into {n_clusters} peer groups.")
                print(f"Logged K-Means model to MLflow. Inertia: {inertia:.4f}")

        except Exception as e:
            logger.error(f"❌ K-Means training failed: {str(e)}")

if __name__ == "__main__":
    asyncio.run(train_kmeans_peer_groups())
