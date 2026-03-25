import pandas as pd
import numpy as np
import math
from uuid import UUID
from datetime import datetime
from typing import Dict, Any, List, Set, Optional
import time
import logging

from app.core.interfaces.repo_interface import ITransactionRepo, IFeatureRepo

logger = logging.getLogger(__name__)

class FeaturePipeline:
    def __init__(self, txn_repo: ITransactionRepo, feature_repo: IFeatureRepo):
        self._txn_repo = txn_repo
        self._feature_repo = feature_repo

    async def run(self, tenant_id: UUID, recompute_all: bool = False, target_ids_override: List[UUID] = None) -> Dict[str, Any]:
        start_time = time.time()
        print(f"[DEBUG] Pipeline started for tenant: {tenant_id} | recompute_all: {recompute_all}")

        # 1. Identify target IDs first for incremental mode.
        target_ids: Set[UUID] = set()
        if target_ids_override is not None:
            print(f"[DEBUG] Using target_ids_override. Count: {len(target_ids_override)}")
            target_ids = set(target_ids_override)
            if not target_ids and not recompute_all:
                print("[DEBUG] No target IDs provided and not recomputing all. Exiting.")
                return {"features_computed": 0, "duration_seconds": round(time.time() - start_time, 2)}
        elif not recompute_all:
            print("[DEBUG] Fetching unanalyzed IDs from database...")
            target_list = await self._txn_repo.get_unanalyzed_ids(tenant_id)
            target_ids = set(target_list)
            print(f"[DEBUG] Found {len(target_ids)} unanalyzed IDs.")
            if not target_ids:
                print("[DEBUG] No unanalyzed IDs found. Exiting.")
                return {"features_computed": 0, "duration_seconds": round(time.time() - start_time, 2)}

        # 2. Fetch transactions.
        if not recompute_all and 0 < len(target_ids) <= 500:
            print(f"[DEBUG] Incremental fetch for {len(target_ids)} targets...")
            transactions = []
            for tid in target_ids:
                txn = await self._txn_repo.get_by_id(tid)
                if txn is not None:
                    transactions.append(txn)
            print(f"[DEBUG] Fetched {len(transactions)} specific transactions.")
        else:
            print("[DEBUG] Full tenant fetch from database for baselines (get_by_tenant)...")
            transactions = await self._txn_repo.get_by_tenant(tenant_id, {})
            print(f"[DEBUG] Fetched {len(transactions)} total transactions for tenant.")

        if not transactions:
            print("[DEBUG] Transaction list is empty. Exiting.")
            return {"features_computed": 0, "duration_seconds": 0}

        print("[DEBUG] Converting transactions to Pandas DataFrame...")
        df = pd.DataFrame([
            {
                "id": txn.id,
                "amount": float(txn.amount),
                "date": txn.date,
                "user_id": txn.user_id,
                "vendor_id": txn.vendor_id,
                "account_id": txn.account_id
            } for txn in transactions
        ])
        print(f"[DEBUG] DataFrame created with shape: {df.shape}")

        # SMALL DATASET GUARD: If < 10 transactions, skip complex window operations that might hang
        if len(df) < 10:
            print("[DEBUG] Small dataset detected. Routing to basic features...")
            return await self._compute_basic_features_only(df, start_time, target_ids, recompute_all)

        # 3. Process Full Features
        print("[DEBUG] Routing to full feature computation...")
        return await self._compute_full_features(df, start_time, target_ids, recompute_all)

    async def _compute_basic_features_only(self, df: pd.DataFrame, start_time: float, target_ids: Set[UUID], recompute_all: bool) -> Dict[str, Any]:
        """
        Simplified computation for tiny datasets to prevent Pandas window hangs.
        """
        print("[DEBUG] Starting basic feature computation...")
        records = []
        df['date'] = pd.to_datetime(df['date'], utc=True)
        
        for _, row in df.iterrows():
            txn_id = row["id"]
            if not recompute_all and txn_id not in target_ids:
                continue

            date = row['date']
            
            record = {
                "transaction_id": txn_id,
                "z_score": 0.0,
                "rolling_avg_30d": float(row["amount"]),
                "deviation_ratio": 1.0,
                "user_avg_amount": float(row["amount"]),
                "user_std_amount": 0.0,
                "amount_vs_user_avg": 1.0,
                "amount_vs_vendor_avg": 1.0,
                "amount_vs_account_avg": 1.0,
                "day_of_week": int(date.dayofweek),
                "hour_of_day": int(date.hour),
                "is_weekend": bool(date.dayofweek in [5, 6]),
                "is_month_end": bool(date.is_month_end),
                "txn_count_last_24h": 1,
                "txn_count_last_7d": 1,
                "freq_ratio": 1.0
            }
            records.append(record)

        if not records:
            print("[DEBUG] No records generated for basic features. Exiting.")
            return {"features_computed": 0, "duration_seconds": round(time.time() - start_time, 2)}

        print(f"[DEBUG] Upserting {len(records)} basic feature records to the database...")
        inserted_count = await self._feature_repo.bulk_upsert(records)
        print(f"[DEBUG] Successfully upserted {inserted_count} basic records.")
        
        return {
            "features_computed": inserted_count,
            "duration_seconds": round(time.time() - start_time, 2),
            "mode": "basic"
        }

    async def _compute_full_features(self, df: pd.DataFrame, start_time: float, target_ids: Set[UUID], recompute_all: bool) -> Dict[str, Any]:
        """
        Original full feature computation with rolling windows.
        """
        print("[DEBUG] Formatting dates and sorting DataFrame...")
        df['date'] = pd.to_datetime(df['date'], utc=True)
        df = df.sort_values(['user_id', 'date'])
        
        print("[DEBUG] Calculating behavioral/baseline features (user, vendor, account averages)...")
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
        
        print("[DEBUG] Calculating time features...")
        # Time Features
        df['day_of_week'] = df['date'].dt.dayofweek
        df['hour_of_day'] = df['date'].dt.hour
        df['is_weekend'] = df['day_of_week'].isin([5, 6])
        df['is_month_end'] = df['date'].dt.is_month_end
        
        print("[DEBUG] Starting windowed features (rolling averages)...")
        # Windowed Features
        try:
            # Remove timezone before rolling — timezone-aware index can hang in pandas
            df['date_naive'] = df['date'].dt.tz_localize(None)
            
            # INCLUDE 'id' to prevent cartesian explosion during merge
            df_roll = df[['id', 'user_id', 'date_naive', 'amount']].copy()
            df_roll = df_roll.sort_values(['user_id', 'date_naive'])
            df_roll = df_roll.set_index('date_naive')
            
            print("[DEBUG] Building rolling groups...")
            rolling_group = df_roll.groupby('user_id')['amount']
            
            print("[DEBUG] Executing rolling 30D mean...")
            rolling_avg = rolling_group.rolling('30D', closed='left', min_periods=1).mean().reset_index(level=0, drop=True)
            
            print("[DEBUG] Executing rolling 1D count...")
            txn_24h = rolling_group.rolling('1D', closed='left', min_periods=1).count().reset_index(level=0, drop=True)
            
            print("[DEBUG] Executing rolling 7D count...")
            txn_7d = rolling_group.rolling('7D', closed='left', min_periods=1).count().reset_index(level=0, drop=True)
            
            # Map results back to sorted df_roll
            df_roll['rolling_avg_30d'] = rolling_avg
            df_roll['txn_count_last_24h'] = txn_24h
            df_roll['txn_count_last_7d'] = txn_7d
            df_roll = df_roll.reset_index()
            
            print("[DEBUG] Merging rolling features back to main DataFrame via 'id'...")
            # MERGE ON 'id' strictly to prevent infinite loops from duplicated timestamps
            df = df.merge(
                df_roll[['id', 'rolling_avg_30d', 'txn_count_last_24h', 'txn_count_last_7d']],
                on='id',
                how='left'
            )
            df = df.drop(columns=['date_naive'])
            print("[DEBUG] Merge successful.")

        except Exception as e:
            logger.error(f"Rolling window computation failed: {e}")
            print(f"[DEBUG] EXCEPTION in rolling window: {e}")
            # Fallback to simple values if rolling fails
            df['rolling_avg_30d'] = df['amount']
            df['txn_count_last_24h'] = 1
            df['txn_count_last_7d'] = 1
        
        print("[DEBUG] Filling NaNs and calculating ratios...")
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
        
        print("[DEBUG] Preparing dictionary records for database insertion...")
        # Prepare Records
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
                "freq_ratio": self._safe_numeric_8_4(row.get("freq_ratio"), 1.0)
            }
            records.append(record)
        
        if not records:
            print("[DEBUG] No records prepared for insertion. Exiting.")
            return {"features_computed": 0, "duration_seconds": round(time.time() - start_time, 2)}

        print(f"[DEBUG] Upserting {len(records)} full feature records to database...")
        inserted_count = await self._feature_repo.bulk_upsert(records)
        print(f"[DEBUG] Upsert complete. Successfully inserted {inserted_count} records.")
        
        return {
            "features_computed": inserted_count,
            "duration_seconds": round(time.time() - start_time, 2),
            "mode": "full"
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