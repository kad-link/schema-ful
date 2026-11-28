#!/usr/bin/env python3
"""
simulate_workload.py

Simulates continuous, high-concurrency database writes and reads
during a zero-downtime database migration.

Tracks:
- Successful transactions
- Failed or blocked write attempts
- Transaction throughput (tx/s)
"""

import os
import random
import string
import time
from datetime import datetime, timezone

# 1. Graceful environment loading (works with or without python-dotenv)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
if os.path.exists(env_path):
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:password@localhost:5432/schemaguard"
)

# 2. Database engine with robust pooling
try:
    from sqlalchemy import create_engine, text
except ImportError:
    raise SystemExit(
        "❌ Error: SQLAlchemy is required to run simulate_workload.py.\n"
        "Please activate your virtual environment or run: pip install -r requirements.txt"
    )

engine = create_engine(
    DATABASE_URL,
    pool_size=20,
    max_overflow=10,
    pool_timeout=5,
    pool_pre_ping=True
)

def random_string(n: int = 8) -> str:
    return "".join(random.choices(string.ascii_lowercase, k=n))

def run_workload():
    success_writes = 0
    failed_writes = 0
    start_time = time.time()
    last_report_time = start_time

    print("=" * 70)
    print("🚀 [LOAD GEN] Starting continuous database write/read traffic...")
    print(f"Target Database: {DATABASE_URL}")
    print("Simulating realistic customer checkouts and dual-writes...")
    print("=" * 70)

    # Initialize sequential ID generators from database to avoid collision overhead
    with engine.connect() as conn:
        next_order_id = conn.execute(text("SELECT COALESCE(MAX(id), 0) + 1 FROM orders")).scalar() or 1
        next_cust_id = conn.execute(text("SELECT COALESCE(MAX(id), 0) + 1 FROM customers")).scalar() or 1
        # Seed an initial pool of valid customer IDs
        cust_rows = conn.execute(text("SELECT id FROM customers ORDER BY id ASC LIMIT 500")).scalars().all()
        valid_cids = list(cust_rows) if cust_rows else [1]

    # Cache state of normalized_email column to adapt seamlessly from legacy -> expanded
    has_normalized_col = False
    col_check_counter = 0

    try:
        while True:
            col_check_counter += 1
            now = datetime.now(timezone.utc)
            cid = random.choice(valid_cids)

            try:
                with engine.connect() as conn:
                    with conn.begin():
                        # Periodically check if Step 1 of migration added normalized_email
                        if not has_normalized_col and col_check_counter % 25 == 0:
                            check_query = text(
                                "SELECT 1 FROM information_schema.columns "
                                "WHERE table_name = 'customers' AND column_name = 'normalized_email'"
                            )
                            has_normalized_col = conn.execute(check_query).scalar() is not None

                        # 1. Simulate new order creation for an active customer
                        conn.execute(
                            text(
                                "INSERT INTO orders (id, customer_id, order_total, status, created_at) "
                                "VALUES (:oid, :cid, :total, 'pending', :now)"
                            ),
                            {
                                "oid": next_order_id,
                                "cid": cid,
                                "total": round(random.uniform(15.0, 350.0), 2),
                                "now": now,
                            }
                        )
                        next_order_id += 1

                        # 2. Simulate customer profile write (adapts cleanly to schema state)
                        rand_email = f"live_user_{random_string(6)}@example.com"
                        norm = rand_email.strip().lower()

                        if has_normalized_col:
                            # Expanded Phase: Dual-write to both columns
                            conn.execute(
                                text(
                                    "INSERT INTO customers (id, full_name, email, normalized_email, created_at) "
                                    "VALUES (:cid, :name, :email, :norm, :now)"
                                ),
                                {
                                    "cid": next_cust_id,
                                    "name": f"Live User {random_string(4)}",
                                    "email": rand_email,
                                    "norm": norm,
                                    "now": now,
                                }
                            )
                        else:
                            # Legacy Phase: Write only to existing legacy column
                            conn.execute(
                                text(
                                    "INSERT INTO customers (id, full_name, email, created_at) "
                                    "VALUES (:cid, :name, :email, :now)"
                                ),
                                {
                                    "cid": next_cust_id,
                                    "name": f"Live User {random_string(4)}",
                                    "email": rand_email,
                                    "now": now,
                                }
                            )

                        # Keep the pool populated with newly created active customers
                        if len(valid_cids) < 1000:
                            valid_cids.append(next_cust_id)
                        next_cust_id += 1

                success_writes += 2
            except Exception as e:
                failed_writes += 1
                print(f"⚠️ [WRITE BLOCKED / FAILED]: {e}")

            current_time = time.time()
            if current_time - last_report_time >= 3.0:
                elapsed = current_time - start_time
                rate = success_writes / max(elapsed, 1)
                print(
                    f"⏱️ [{elapsed:5.1f}s] Successful Writes: {success_writes:6d} | "
                    f"Failures/Blocks: {failed_writes:2d} | Rate: {rate:5.1f} tx/s"
                )
                last_report_time = current_time

            # Pacing sleep (~50 transactions per second)
            time.sleep(0.035)

    except KeyboardInterrupt:
        total_time = time.time() - start_time
        total_attempts = success_writes + failed_writes
        if total_attempts > 0:
            success_pct = (success_writes * 100.0) / max(total_attempts, 1)
        else:
            success_pct = 100.0

        print("\n" + "=" * 70)
        print("🛑 [LOAD GEN] Workload simulation stopped.")
        print(f"Total Elapsed Time : {total_time:.2f} seconds")
        print(f"Successful Writes  : {success_writes:,}")
        print(f"Failed / Blocked   : {failed_writes:,}")
        print(f"Transaction Success: {success_pct:.2f}%")
        print("=" * 70)

if __name__ == "__main__":
    run_workload()
