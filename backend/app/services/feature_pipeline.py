import pandas as pd
import numpy as np
import math
from uuid import UUID
from datetime import datetime
from typing import Dict, Any, List, Set, Optional
import time
import logging
import joblib
import os

from app.core.interfaces.repo_interface import ITransactionRepo, IFeatureRepo

logger = logging.getLogger(__name__)

class FeaturePipeline:
    def __init__(self, txn_repo: ITransactionRepo, feature_repo: IFeatureRepo):
        self._txn_repo = txn_repo
        self._feature_repo = feature_repo
        self._kmeans_model = None
        self._kmeans_scaler = None
        self._vendor_clusters = None

    def _load_kmeans_artifacts(self):
        if self._kmeans_model is None:
            model_path = "ml_training/artifacts/kmeans/kmeans_model.joblib"
            scaler_path = "ml_training/artifacts/kmeans/kmeans_scaler.joblib"
            mapping_path = "ml_training/artifacts/kmeans/vendor_clusters.joblib"
            if all(os.path.exists(p) for p in [model_path, scaler_path, mapping_path]):
                try:
                    self._kmeans_model = joblib.load(model_path)
                    self._kmeans_scaler = joblib.load(scaler_path)
                    self._vendor_clusters = joblib.load(mapping_path)
                except Exception as e:
                    logger.error(f"Error loading K-Means artifacts: {e}")
            else:
                logger.warning("K-Means artifacts missing; peer group features will be null.")

    async def run(self, tenant_id: UUID, recompute_all: bool = False, target_ids_override: List[UUID] = None) -> Dict[str, Any]:
        start_time = time.time()
        self._load_kmeans_artifacts()

        # 1. Identify target IDs first for incremental mode.
        target_ids: Set[UUID] = set()
        if target_ids_override is not None:
            target_ids = set(target_ids_override)
            if not target_ids and not recompute_all:
                return {"features_computed": 0, "duration_seconds": round(time.time() - start_time, 2)}
        elif not recompute_all:
            target_list = await self._txn_repo.get_unanalyzed_ids(tenant_id)
            target_ids = set(target_list)
            if not target_ids:
                return {"features_computed": 0, "duration_seconds": round(time.time() - start_time, 2)}

        # 2. Fetch transactions.
        if not recompute_all and 0 < len(target_ids) <= 500:
            logger.info(f"FeaturePipeline: incremental fetch for {len(target_ids)} targets")
            transactions = []
            for tid in target_ids:
                txn = await self._txn_repo.get_by_id(tid)
                if txn is not None:
                    transactions.append(txn)
        else:
            logger.info("FeaturePipeline: full tenant fetch for baselines")
            transactions = await self._txn_repo.get_by_tenant(tenant_id, {})

        if not transactions:
            return {"features_computed": 0, "duration_seconds": 0}

        # 3. Process DataFrame
        data = []
        for txn in transactions:
            data.append({
                "id": txn.id,
                "amount": float(txn.amount),
                "date": txn.date,
                "user_id": txn.user_id,
                "vendor_id": txn.vendor_id,
                "account_id": txn.account_id
            })
        
        df = pd.DataFrame(data)
        df['date'] = pd.to_datetime(df['date'], utc=True)
        df = df.sort_values(['user_id', 'date'])
        
        # 4. Compute Features (Optimized Vectorized Operations)
        
        # Behavioral/Baseline Features
        user_stats = df.groupby('user_id')['amount'].agg(['mean', 'std']).rename(columns={'mean': 'user_avg', 'std': 'user_std'})
        df = df.merge(user_stats, on='user_id', how='left')
        df['z_score'] = (df['amount'] - df['user_avg']) / df['user_std'].replace(0, np.nan)
        df['z_score'] = df['z_score'].fillna(0)
        df['amount_vs_user_avg'] = df['amount'] / df['user_avg'].replace(0, np.nan)
        
        vendor_avg = df.groupby('vendor_id')['amount'].transform('mean')
        df['amount_vs_vendor_avg'] = df['amount'] / vendor_avg.replace(0, np.nan)
        
        account_avg = df.groupby('account_id')['amount'].transform('mean')
        df['amount_vs_account_avg'] = df['amount'] / account_avg.replace(0, np.nan)
        
        # Time Features
        df['day_of_week'] = df['date'].dt.dayofweek
        df['hour_of_day'] = df['date'].dt.hour
        df['is_weekend'] = df['day_of_week'].isin([5, 6])
        df['is_month_end'] = df['date'].dt.is_month_end
        
        # Windowed Features (Rolling windows need date index)
        df_roll = df[['user_id', 'date', 'amount']].copy()
        df_roll = df_roll.set_index('date')
        rolling_group = df_roll.groupby('user_id')['amount']
        
        df['rolling_avg_30d'] = rolling_group.rolling('30D', closed='left').mean().reset_index(level=0, drop=True).values
        df['txn_count_last_24h'] = rolling_group.rolling('1D', closed='left').count().reset_index(level=0, drop=True).values
        df['txn_count_last_7d'] = rolling_group.rolling('7D', closed='left').count().reset_index(level=0, drop=True).values
        
        # Fill NaNs from rolling
        df['rolling_avg_30d'] = df['rolling_avg_30d'].fillna(df['amount'])
        df['txn_count_last_24h'] = df['txn_count_last_24h'].fillna(0).astype(int)
        df['txn_count_last_7d'] = df['txn_count_last_7d'].fillna(0).astype(int)
        
        df['deviation_ratio'] = df['amount'] / df['rolling_avg_30d'].replace(0, np.nan)
        df['deviation_ratio'] = df['deviation_ratio'].fillna(1.0)
        
        user_baseline_freq = df.groupby('user_id')['txn_count_last_7d'].transform('median')
        user_baseline_freq_safe = user_baseline_freq.where(user_baseline_freq != 0, 1.0)
        df['freq_ratio'] = df['txn_count_last_7d'] / user_baseline_freq_safe
        df['freq_ratio'] = df['freq_ratio'].fillna(1.0)

        # Peer Group Features (K-Means)
        if self._kmeans_model:
            df['vendor_cluster_id'] = df['vendor_id'].map(self._vendor_clusters)
            # For each txn, calculate distance from assigned cluster centroid
            def calc_dist(row):
                cid = row['vendor_cluster_id']
                if pd.isna(cid): return 0.0
                centroid = self._kmeans_model.cluster_centers_[int(cid)]
                cluster_avg = centroid[0]
                return abs(row['amount'] - cluster_avg) / (cluster_avg + 1)
            
            df['peer_distance_score'] = df.apply(calc_dist, axis=1)
        else:
            df['vendor_cluster_id'] = None
            df['peer_distance_score'] = 0.0
        
        # 5. Prepare Records for Database
        records = []
        df = df.replace({np.nan: None})
        
        for _, row in df.iterrows():
            txn_id = row["id"]
            if not recompute_all and txn_id not in target_ids:
                continue

            record = {
                "transaction_id": txn_id,
                "z_score": self._safe_numeric_8_4(row.get("z_score"), 0.0),
                "rolling_avg_30d": self._safe_float(row.get("rolling_avg_30d"), self._safe_float(row.get("amount"), 0.0)),
                "deviation_ratio": self._safe_numeric_8_4(row.get("deviation_ratio"), 1.0),
                "user_avg_amount": self._safe_float(row.get("user_avg"), 0.0),
                "user_std_amount": self._safe_float(row.get("user_std"), 0.0),
                "amount_vs_user_avg": self._safe_numeric_8_4(row.get("amount_vs_user_avg"), 1.0),
                "amount_vs_vendor_avg": self._safe_numeric_8_4(row.get("amount_vs_vendor_avg"), 1.0),
                "amount_vs_account_avg": self._safe_numeric_8_4(row.get("amount_vs_account_avg"), 1.0),
                "day_of_week": self._safe_int(row.get("day_of_week"), 0),
                "hour_of_day": self._safe_int(row.get("hour_of_day"), 0),
                "is_weekend": bool(row.get("is_weekend", False)),
                "is_month_end": bool(row.get("is_month_end", False)),
                "txn_count_last_24h": self._safe_int(row.get("txn_count_last_24h"), 0),
                "txn_count_last_7d": self._safe_int(row.get("txn_count_last_7d"), 0),
                "freq_ratio": self._safe_numeric_8_4(row.get("freq_ratio"), 1.0),
                "vendor_cluster_id": self._safe_int(row.get("vendor_cluster_id"), None) if row.get("vendor_cluster_id") is not None else None,
                "peer_distance_score": self._safe_numeric_8_4(row.get("peer_distance_score"), 0.0)
            }
            records.append(record)
        
        if not records:
            return {"features_computed": 0, "duration_seconds": round(time.time() - start_time, 2)}

        # 6. Bulk Upsert
        logger.info(f"FeaturePipeline: upserting {len(records)} feature rows")
        inserted_count = await self._feature_repo.bulk_upsert(records)
        
        duration = time.time() - start_time
        return {
            "features_computed": inserted_count,
            "duration_seconds": round(duration, 2)
        }

    def _safe_float(self, value: Any, default: float = 0.0) -> float:
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return default
        try:
            f = float(value)
            if not math.isfinite(f):
                return default
            return f
        except (TypeError, ValueError):
            return default

    def _safe_numeric_8_4(self, value: Any, default: float = 0.0) -> float:
        f = self._safe_float(value, default)
        if f > 9999.9999: return 9999.9999
        if f < -9999.9999: return -9999.9999
        return round(f, 4)

    def _safe_int(self, value: Any, default: int = 0) -> int:
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return default
        try:
            return int(value)
        except (TypeError, ValueError):
            return default
