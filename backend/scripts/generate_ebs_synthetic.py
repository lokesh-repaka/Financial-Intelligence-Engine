import pandas as pd
import random
import uuid
import os
from datetime import datetime, timedelta

def generate_ebs_data(n=2400):
    """
    Generates Oracle EBS-modeled synthetic financial data.
    Fields: Invoice_ID, Vendor_Name, Amount, Currency, Invoice_Date, Pay_Group, Created_By, etc.
    """
    vendors = ["Global Logistics Inc", "Tech Solutions LLC", "Office Depot", "Amazon Web Services", 
               "Azure Cloud", "Delta Airlines", "Marriott Intl", "Starbucks Corp", "Oracle Corp", "SAP SE"]
    users = [f"ERP_FIN_{i:03d}" for i in range(1, 21)]
    pay_groups = ["Standard", "Immediate", "Employee Reimbursement", "Priority"]
    currencies = ["USD", "EUR", "GBP"]
    
    data = []
    base_date = datetime(2026, 1, 1)
    
    print(f"Generating {n} EBS-style records...")

    for i in range(n):
        user_id = random.choice(users)
        vendor = random.choice(vendors)
        
        # Determine Anomaly Type (if any)
        # ~12% overall anomaly rate
        rand = random.random()
        is_anomaly = False
        anomaly_type = "None"
        
        if rand < 0.03: # High spike
            amount = round(random.uniform(25000, 75000), 2)
            is_anomaly = True
            anomaly_type = "Amount Spike"
        elif rand < 0.06: # Weird vendor for this user (peer group deviation)
            amount = round(random.uniform(500, 2000), 2)
            # Users 1-10 usually use first 5 vendors, Users 11-20 use last 5
            # We flip it
            if user_id in users[:10]:
                vendor = random.choice(vendors[5:])
            else:
                vendor = random.choice(vendors[:5])
            is_anomaly = True
            anomaly_type = "Vendor Affinity Deviation"
        elif rand < 0.09: # Weekend / Odd hours
            amount = round(random.uniform(50, 500), 2)
            txn_date = base_date + timedelta(days=random.randint(0, 80), hours=random.randint(1, 4))
            is_anomaly = True
            anomaly_type = "Odd Hour"
        else: # Normal
            amount = round(random.uniform(10, 3000), 2)
            txn_date = base_date + timedelta(days=random.randint(0, 80), hours=random.randint(9, 17))

        data.append({
            "invoice_id": f"EBS_{i:06d}",
            "vendor_id": vendor, # Using vendor name as ID for easier visibility
            "amount": amount,
            "currency": random.choice(currencies),
            "date": txn_date.strftime("%Y-%m-%d %H:%M:%S"),
            "pay_group": random.choice(pay_groups),
            "user_id": user_id,
            "is_anomaly_label": is_anomaly,
            "anomaly_reason": anomaly_type
        })

    # GAP-7.1: Deliberate Duplicates
    for j in range(20):
        original = random.choice([d for d in data if not d["is_anomaly_label"]])
        duplicate = original.copy()
        duplicate["invoice_id"] = f"DUP_{j:03d}"
        # Same amount, vendor, user, close date
        orig_date = datetime.strptime(original["date"], "%Y-%m-%d %H:%M:%S")
        duplicate["date"] = (orig_date + timedelta(minutes=random.randint(1, 10))).strftime("%Y-%m-%d %H:%M:%S")
        duplicate["is_anomaly_label"] = True
        duplicate["anomaly_reason"] = "Duplicate"
        data.append(duplicate)

    df = pd.DataFrame(data)
    # Shuffle
    df = df.sample(frac=1).reset_index(drop=True)
    
    output_path = "ml_training/ebs_synthetic_dataset.csv"
    os.makedirs("ml_training", exist_ok=True)
    df.to_csv(output_path, index=False)
    
    print(f"✅ Generated {len(df)} records in {output_path}")
    print(f"Known Anomaly Rate: {(df['is_anomaly_label'] == True).sum() / len(df) * 100:.2f}%")

if __name__ == "__main__":
    generate_ebs_data(2400)
