import pandas as pd
import random
import uuid
from datetime import datetime, timedelta

def generate_transactions(n=500):
    users = [f"USER_{i}" for i in range(1, 11)]
    accounts = [f"ACC_{i}" for i in range(1, 11)]
    vendors = [f"VEND_{i}" for i in range(1, 21)]
    types = ["purchase", "transfer", "withdrawal", "payment"]
    
    data = []
    base_date = datetime(2026, 3, 1, 12, 0, 0)
    
    for i in range(n):
        user_id = random.choice(users)
        
        # Normal transaction or anomaly?
        is_anomaly = random.random() < 0.1 # 10% anomalies
        
        if is_anomaly:
            # Type 1: High Amount
            amount = round(random.uniform(5000, 15000), 2)
            # Type 2: Late night / Weekend (handled by date logic)
            txn_date = base_date + timedelta(days=random.randint(0, 20), hours=random.randint(0, 23))
        else:
            amount = round(random.uniform(10, 500), 2)
            txn_date = base_date + timedelta(days=random.randint(0, 20), hours=random.randint(9, 17))
            
        data.append({
            "transaction_id": f"TXN_{i:04d}",
            "amount": amount,
            "date": txn_date.strftime("%Y-%m-%d %H:%M:%S"),
            "user_id": user_id,
            "account_id": random.choice(accounts),
            "vendor_id": random.choice(vendors),
            "transaction_type": random.choice(types)
        })
        
    # Extra anomaly: Rapid succession for one user
    target_user = "USER_99"
    rapid_base = datetime(2026, 3, 15, 14, 0, 0)
    for i in range(10):
        data.append({
            "transaction_id": f"TXN_RAPID_{i}",
            "amount": round(random.uniform(100, 200), 2),
            "date": (rapid_base + timedelta(minutes=i*2)).strftime("%Y-%m-%d %H:%M:%S"),
            "user_id": target_user,
            "account_id": "ACC_99",
            "vendor_id": "VEND_99",
            "transaction_type": "purchase"
        })

    df = pd.DataFrame(data)
    # Shuffle
    df = df.sample(frac=1).reset_index(drop=True)
    df.to_csv("test_large_dataset.csv", index=False)
    print(f"Generated {len(df)} transactions in test_large_dataset.csv")

if __name__ == "__main__":
    generate_transactions(500)
