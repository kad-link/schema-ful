#!/usr/bin/env python3
"""
generate_legacy_data.py

Deterministic generator for a legacy PostgreSQL dataset simulating an inherited
production database with customer duplicate emails, orders, and addresses.

This script outputs valid PostgreSQL SQL to data/legacy_customers.sql, which can
subsequently be loaded via psql to demonstrate zero-downtime database migrations
(e.g., expand/contract deduplication patterns).
"""

from __future__ import annotations

import os
import random
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

# Configuration constants
DEFAULT_SEED: int = 42
TOTAL_CUSTOMERS: int = 220_000
TOTAL_ORDERS: int = 300_000
TOTAL_ADDRESSES: int = 250_000

# Email distribution specifications
TARGET_DUPLICATE_GROUPS: int = 15_000
NUM_NULL_EMAILS: int = 2_500
NUM_EMPTY_EMAILS: int = 1_500

BATCH_SIZE: int = 1_000
OUTPUT_FILE_PATH: str = os.path.join("data", "legacy_customers.sql")

# Realistic name and domain pools for synthetic data generation
FIRST_NAMES: Tuple[str, ...] = (
    "James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael", "Linda",
    "William", "Elizabeth", "David", "Barbara", "Richard", "Susan", "Joseph", "Jessica",
    "Thomas", "Sarah", "Charles", "Karen", "Christopher", "Nancy", "Daniel", "Margaret",
    "Matthew", "Lisa", "Anthony", "Betty", "Mark", "Dorothy", "Donald", "Sandra",
    "Steven", "Ashley", "Paul", "Kimberly", "Andrew", "Donna", "Joshua", "Emily",
    "Kenneth", "Michelle", "Kevin", "Carol", "Brian", "Amanda", "George", "Melissa",
    "Edward", "Deborah", "Ronald", "Stephanie", "Timothy", "Rebecca", "Jason", "Sharon",
    "Jeffrey", "Laura", "Ryan", "Cynthia", "Jacob", "Kathleen", "Gary", "Amy",
    "Nicholas", "Shirley", "Eric", "Angela", "Jonathan", "Helen", "Stephen", "Anna",
    "Larry", "Brenda", "Justin", "Pamela", "Scott", "Nicole", "Brandon", "Emma",
    "Benjamin", "Samantha", "Samuel", "Katherine", "Gregory", "Christine", "Frank", "Debra",
    "Alexander", "Rachel", "Raymond", "Catherine", "Patrick", "Carolyn", "Jack", "Janet",
    "Dennis", "Ruth", "Jerry", "Maria", "Tyler", "Heather", "Aaron", "Diane",
    "Jose", "Virginia", "Adam", "Julie", "Henry", "Joyce", "Nathan", "Victoria",
    "Douglas", "Olivia", "Zachary", "Kelly", "Peter", "Christina", "Kyle", "Lauren",
    "Walter", "Joan", "Ethan", "Evelyn", "Jeremy", "Judith", "Harold", "Megan",
    "Keith", "Cheryl", "Christian", "Andrea", "Roger", "Hannah", "Noah", "Martha"
)

LAST_NAMES: Tuple[str, ...] = (
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas",
    "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson", "White",
    "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker", "Young",
    "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores",
    "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell",
    "Carter", "Roberts", "Gomez", "Phillips", "Evans", "Turner", "Diaz", "Parker",
    "Cruz", "Edwards", "Collins", "Reyes", "Stewart", "Morris", "Morales", "Murphy",
    "Cook", "Rogers", "Gutierrez", "Ortiz", "Morgan", "Cooper", "Peterson", "Bailey",
    "Reed", "Kelly", "Howard", "Ramos", "Kim", "Cox", "Ward", "Richardson",
    "Watson", "Brooks", "Chavez", "Wood", "James", "Bennett", "Gray", "Mendoza",
    "Ruiz", "Hughes", "Price", "Alvarez", "Castillo", "Sanders", "Patel", "Myers",
    "Long", "Ross", "Foster", "Jimenez", "Powell", "Jenkins", "Perry", "Russell",
    "Sullivan", "Bell", "Coleman", "Butler", "Henderson", "Barnes", "O'Connor", "O'Brien",
    "D'Angelo", "McDonald", "MacLeod", "Van der Berg"
)

DOMAINS: Tuple[str, ...] = (
    "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com",
    "aol.com", "proton.me", "mail.com", "zoho.com", "example.com",
    "corpmail.net", "enterprise.org", "acmemail.com", "apexsolutions.io", "legacybiz.com"
)

STREET_NAMES: Tuple[str, ...] = (
    "Main St", "Oak Ave", "Pine Rd", "Maple Dr", "Cedar Ln", "Elm St",
    "Washington Blvd", "Lakeview Dr", "Park Ave", "Highland St", "Sunset Blvd",
    "Broadway", "Market St", "Chestnut St", "Walnut St", "Spring St", "Ridge Rd",
    "Lincoln Way", "River Rd", "Church St", "Adams Ave", "Center St", "Valley Rd",
    "Forest Ave", "Meadow Ln", "Hillside Dr", "Industrial Pkwy", "Grand Ave", "Franklin St"
)

UNIT_DESIGNATORS: Tuple[str, ...] = (
    "", "", "", "", "Apt 1B", "Apt 2A", "Apt 3C", "Apt 4D", "Suite 100",
    "Suite 250", "Suite 300", "Unit 4", "Floor 2", "Bldg B"
)

CITIES_METADATA: Tuple[Tuple[str, str, str], ...] = (
    ("New York", "NY", "100"), ("Los Angeles", "CA", "900"), ("Chicago", "IL", "606"),
    ("Houston", "TX", "770"), ("Phoenix", "AZ", "850"), ("Philadelphia", "PA", "191"),
    ("San Antonio", "TX", "782"), ("San Diego", "CA", "921"), ("Dallas", "TX", "752"),
    ("Austin", "TX", "787"), ("San Jose", "CA", "951"), ("Jacksonville", "FL", "322"),
    ("Fort Worth", "TX", "761"), ("Columbus", "OH", "432"), ("Charlotte", "NC", "282"),
    ("Indianapolis", "IN", "462"), ("San Francisco", "CA", "941"), ("Seattle", "WA", "981"),
    ("Denver", "CO", "802"), ("Oklahoma City", "OK", "731"), ("Nashville", "TN", "372"),
    ("Boston", "MA", "021"), ("Portland", "OR", "972"), ("Las Vegas", "NV", "891"),
    ("Detroit", "MI", "482"), ("Memphis", "TN", "381"), ("Louisville", "KY", "402"),
    ("Baltimore", "MD", "212"), ("Milwaukee", "WI", "532"), ("Albuquerque", "NM", "871"),
    ("Tucson", "AZ", "857"), ("Fresno", "CA", "937"), ("Sacramento", "CA", "958"),
    ("Mesa", "AZ", "852"), ("Kansas City", "MO", "641"), ("Atlanta", "GA", "303"),
    ("Omaha", "NE", "681"), ("Raleigh", "NC", "276"), ("Miami", "FL", "331"),
    ("Minneapolis", "MN", "554")
)

ORDER_STATUSES: Tuple[str, ...] = (
    "pending", "processing", "shipped", "delivered", "cancelled"
)
ORDER_STATUS_WEIGHTS: Tuple[float, ...] = (0.05, 0.10, 0.25, 0.50, 0.10)


def sql_escape_string(val: Optional[str]) -> str:
    """
    Escape a string literal for standard PostgreSQL SQL insertion.
    Returns 'NULL' for None values.
    """
    if val is None:
        return "NULL"
    return "'" + val.replace("'", "''") + "'"


def normalize_email(email: Optional[str]) -> Optional[str]:
    """
    Apply customer email normalization matching the migration requirement:
    LOWER(TRIM(email)). Empty and whitespace-only strings normalize to None.
    """
    if email is None:
        return None
    trimmed = email.strip()
    if not trimmed:
        return None
    return trimmed.lower()


def generate_casing_whitespace_variant(
    rng: random.Random, base_email: str, variant_idx: int
) -> str:
    """
    Generate realistic variations in casing and leading/trailing whitespace
    for a normalized base email, representing dirty legacy data.
    """
    if variant_idx == 0:
        # First occurrence: clean lowercase or slight capitalization
        return base_email if rng.random() < 0.65 else base_email.capitalize()

    username, domain = base_email.split("@", 1)
    variant_type = rng.choice([
        "cap_user",
        "upper_user",
        "leading_space",
        "trailing_space",
        "surrounding_spaces",
        "upper_all",
        "tab_leading",
        "cap_domain",
        "mixed_spaces",
    ])

    if variant_type == "cap_user":
        return f"{username.capitalize()}@{domain}"
    elif variant_type == "upper_user":
        return f"{username.upper()}@{domain}"
    elif variant_type == "leading_space":
        return f" {base_email}"
    elif variant_type == "trailing_space":
        return f"{base_email} "
    elif variant_type == "surrounding_spaces":
        return f"  {username.capitalize()}@{domain}  "
    elif variant_type == "upper_all":
        return f"{username.upper()}@{domain.upper()}"
    elif variant_type == "tab_leading":
        return f"\t{base_email}"
    elif variant_type == "cap_domain":
        return f"{username}@{domain.capitalize()}"
    else:
        return f" {username.capitalize()}@{domain.capitalize()} "


def generate_customer_dataset(
    rng: random.Random,
    total_customers: int,
    target_duplicate_groups: int,
    num_null_emails: int,
    num_empty_emails: int,
) -> Tuple[List[Tuple[int, str, Optional[str], datetime]], Dict[str, int]]:
    """
    Deterministically build customer records with the specified duplicate and null profiles.
    Returns the list of customers and validation counts for email groups.
    """
    print(f"Generating {total_customers:,} customer records...")

    # Multi-year span: 2020-01-01 to 2024-12-31 (5 years)
    start_dt = datetime(2020, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    span_seconds = int((datetime(2024, 12, 31, 23, 59, 59, tzinfo=timezone.utc) - start_dt).total_seconds())

    # Duplicate group sizes distribution:
    # 13,000 groups of size 2 = 26,000 records
    # 1,700 groups of size 3  = 5,100 records
    # 300 groups of size 4    = 1,200 records
    # Total = 15,000 duplicate groups, 32,300 customer records
    group_sizes: List[int] = [2] * 13_000 + [3] * 1_700 + [4] * 300
    rng.shuffle(group_sizes)

    total_records_in_dup_groups = sum(group_sizes)
    num_unique_email_customers = (
        total_customers - total_records_in_dup_groups - num_null_emails - num_empty_emails
    )
    if num_unique_email_customers < 0:
        raise ValueError("Configuration requires more customers than total_customers.")

    total_distinct_base_emails = target_duplicate_groups + num_unique_email_customers

    print(f"  - Unique email customers: {num_unique_email_customers:,}")
    print(f"  - Duplicate groups: {target_duplicate_groups:,} ({total_records_in_dup_groups:,} customer records)")
    print(f"  - NULL email records: {num_null_emails:,}")
    print(f"  - Empty/whitespace email records: {num_empty_emails:,}")
    print(f"  - Total distinct normalized email groups: {total_distinct_base_emails:,}")

    # Generate pool of distinct normalized email bases
    # To ensure 100% uniqueness without collisions, we use deterministic indexing
    base_emails: List[str] = []
    num_first = len(FIRST_NAMES)
    num_last = len(LAST_NAMES)
    num_domains = len(DOMAINS)

    for i in range(total_distinct_base_emails):
        fn = FIRST_NAMES[i % num_first].lower().replace("'", "")
        ln = LAST_NAMES[(i // num_first) % num_last].lower().replace("'", "").replace(" ", "")
        domain = DOMAINS[(i // (num_first * num_last)) % num_domains]
        cycle = i // (num_first * num_last * num_domains)
        suffix = f"{cycle}" if cycle > 0 else ""
        base_emails.append(f"{fn}.{ln}{suffix}@{domain}")

    # Partition base emails into duplicate group seeds and unique email seeds
    dup_base_emails = base_emails[:target_duplicate_groups]
    unique_base_emails = base_emails[target_duplicate_groups:]

    # Prepare raw email values
    email_values: List[Optional[str]] = []

    # 1. Duplicate email values with casing and whitespace variations
    for group_idx, (base_email, size) in enumerate(zip(dup_base_emails, group_sizes)):
        for variant_idx in range(size):
            variant_val = generate_casing_whitespace_variant(rng, base_email, variant_idx)
            email_values.append(variant_val)

    # 2. Unique email values
    email_values.extend(unique_base_emails)

    # 3. NULL email values
    email_values.extend([None] * num_null_emails)

    # 4. Empty or whitespace-only email values
    whitespace_samples = ["", " ", "   ", "\t", "  "]
    for i in range(num_empty_emails):
        email_values.append(whitespace_samples[i % len(whitespace_samples)])

    # Deterministically shuffle email values across customers
    rng.shuffle(email_values)

    customers: List[Tuple[int, str, Optional[str], datetime]] = []
    email_group_counter: Counter[str] = Counter()

    for cust_id in range(1, total_customers + 1):
        fn = rng.choice(FIRST_NAMES)
        ln = rng.choice(LAST_NAMES)
        full_name = f"{fn} {ln}"
        raw_email = email_values[cust_id - 1]

        # Timestamp distributed across multi-year span
        rand_sec = rng.randint(0, span_seconds)
        created_at = start_dt + timedelta(seconds=rand_sec)

        customers.append((cust_id, full_name, raw_email, created_at))

        # Track normalization for validation
        norm = normalize_email(raw_email)
        if norm is not None:
            email_group_counter[norm] += 1

    return customers, dict(email_group_counter)


def generate_orders_and_addresses(
    rng: random.Random,
    customers: List[Tuple[int, str, Optional[str], datetime]],
    total_orders: int,
    total_addresses: int,
) -> Tuple[
    List[Tuple[int, int, float, str, datetime]],
    List[Tuple[int, int, str, str, Optional[str], datetime]]
]:
    """
    Generate realistic orders and addresses referencing valid customer IDs.
    Ensures timestamps logically follow customer creation.
    """
    print(f"Generating {total_orders:,} orders and {total_addresses:,} addresses...")
    num_customers = len(customers)

    # Cache customer creation dates for fast lookup
    cust_created_map = [c[3] for c in customers]

    # Generate orders
    orders: List[Tuple[int, int, float, str, datetime]] = []
    for order_id in range(1, total_orders + 1):
        # Pick customer (uniform with some skew)
        cust_id = rng.randint(1, num_customers)
        cust_dt = cust_created_map[cust_id - 1]

        if rng.random() < 0.70:
            order_total = round(rng.uniform(12.00, 185.00), 2)
        else:
            order_total = round(rng.uniform(185.01, 1450.00), 2)

        status = rng.choices(ORDER_STATUSES, weights=ORDER_STATUS_WEIGHTS, k=1)[0]

        offset_seconds = rng.randint(300, 365 * 86400)
        order_created_at = cust_dt + timedelta(seconds=offset_seconds)

        orders.append((order_id, cust_id, order_total, status, order_created_at))

    # Generate addresses
    addresses: List[Tuple[int, int, str, str, Optional[str], datetime]] = []
    city_count = len(CITIES_METADATA)

    primary_customers = list(range(1, min(num_customers + 1, 200_001)))
    remaining_addresses_needed = total_addresses - len(primary_customers)

    additional_cust_ids = [rng.randint(1, num_customers) for _ in range(remaining_addresses_needed)]
    all_assigned_cust_ids = primary_customers + additional_cust_ids
    rng.shuffle(all_assigned_cust_ids)

    for addr_id in range(1, total_addresses + 1):
        cust_id = all_assigned_cust_ids[addr_id - 1]
        cust_dt = cust_created_map[cust_id - 1]

        city_name, state_code, zip_prefix = CITIES_METADATA[rng.randint(0, city_count - 1)]
        street_num = rng.randint(100, 9999)
        street_name = rng.choice(STREET_NAMES)
        unit = rng.choice(UNIT_DESIGNATORS)

        if unit:
            address_line = f"{street_num} {street_name}, {unit}"
        else:
            address_line = f"{street_num} {street_name}"

        zip_suffix = f"{rng.randint(10, 99):02d}"
        if rng.random() < 0.15:
            postal_code: Optional[str] = f"{zip_prefix}{zip_suffix}-{rng.randint(1000, 9999)}"
        elif rng.random() < 0.01:
            postal_code = None
        else:
            postal_code = f"{zip_prefix}{zip_suffix}"

        offset_seconds = rng.randint(0, 180 * 86400)
        addr_created_at = cust_dt + timedelta(seconds=offset_seconds)

        addresses.append((addr_id, cust_id, address_line, city_name, postal_code, addr_created_at))

    return orders, addresses


def write_sql_dataset(
    output_path: str,
    customers: List[Tuple[int, str, Optional[str], datetime]],
    orders: List[Tuple[int, int, float, str, datetime]],
    addresses: List[Tuple[int, int, str, str, Optional[str], datetime]],
    batch_size: int = BATCH_SIZE,
) -> None:
    """
    Stream PostgreSQL DDL and batched multi-row INSERT statements to the output file.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    print(f"Writing SQL dataset to '{output_path}'...")

    total_records = len(customers) + len(orders) + len(addresses)
    written_records = 0
    start_time = time.time()

    with open(output_path, "w", encoding="utf-8", buffering=1024 * 1024) as f:
        f.write("-- =============================================================================\n")
        f.write("-- Legacy Customers Database Dump for Migration Testing\n")
        f.write(f"-- Generated: {datetime.now(timezone.utc).isoformat()}\n")
        f.write(f"-- Customers: {len(customers):,} | Orders: {len(orders):,} | Addresses: {len(addresses):,}\n")
        f.write("-- =============================================================================\n\n")
        f.write("BEGIN;\n\n")

        # 1. DDL Schema
        f.write("-- 1. Table Definitions\n")
        f.write("CREATE TABLE IF NOT EXISTS customers (\n")
        f.write("    id INTEGER PRIMARY KEY,\n")
        f.write("    full_name VARCHAR(120) NOT NULL,\n")
        f.write("    email VARCHAR(255),\n")
        f.write("    created_at TIMESTAMPTZ NOT NULL\n")
        f.write(");\n\n")

        f.write("CREATE TABLE IF NOT EXISTS orders (\n")
        f.write("    id INTEGER PRIMARY KEY,\n")
        f.write("    customer_id INTEGER NOT NULL REFERENCES customers(id),\n")
        f.write("    order_total NUMERIC(10, 2) NOT NULL,\n")
        f.write("    status VARCHAR(30) NOT NULL,\n")
        f.write("    created_at TIMESTAMPTZ NOT NULL\n")
        f.write(");\n\n")

        f.write("CREATE TABLE IF NOT EXISTS addresses (\n")
        f.write("    id INTEGER PRIMARY KEY,\n")
        f.write("    customer_id INTEGER NOT NULL REFERENCES customers(id),\n")
        f.write("    address_line VARCHAR(255) NOT NULL,\n")
        f.write("    city VARCHAR(100) NOT NULL,\n")
        f.write("    postal_code VARCHAR(20),\n")
        f.write("    created_at TIMESTAMPTZ NOT NULL\n")
        f.write(");\n\n")

        # 2. Insert Customers
        f.write("-- 2. Customers Data\n")
        num_cust = len(customers)
        for i in range(0, num_cust, batch_size):
            batch = customers[i : i + batch_size]
            rows: List[str] = []
            for cid, fname, email, created_at in batch:
                ts_str = created_at.strftime("%Y-%m-%d %H:%M:%S%z")
                rows.append(
                    f"({cid}, {sql_escape_string(fname)}, {sql_escape_string(email)}, '{ts_str}')"
                )
            f.write(
                "INSERT INTO customers (id, full_name, email, created_at) VALUES\n  "
                + ",\n  ".join(rows)
                + ";\n"
            )
            written_records += len(batch)
            if (i + batch_size) % 50_000 < batch_size or (i + batch_size) >= num_cust:
                pct = (written_records / total_records) * 100
                print(f"  Progress: {written_records:,}/{total_records:,} records written ({pct:.1f}%)...")

        # 3. Insert Orders
        f.write("\n-- 3. Orders Data\n")
        num_orders = len(orders)
        for i in range(0, num_orders, batch_size):
            batch = orders[i : i + batch_size]
            rows = []
            for oid, cid, total, status, created_at in batch:
                ts_str = created_at.strftime("%Y-%m-%d %H:%M:%S%z")
                rows.append(
                    f"({oid}, {cid}, {total:.2f}, {sql_escape_string(status)}, '{ts_str}')"
                )
            f.write(
                "INSERT INTO orders (id, customer_id, order_total, status, created_at) VALUES\n  "
                + ",\n  ".join(rows)
                + ";\n"
            )
            written_records += len(batch)
            if (i + batch_size) % 50_000 < batch_size or (i + batch_size) >= num_orders:
                pct = (written_records / total_records) * 100
                print(f"  Progress: {written_records:,}/{total_records:,} records written ({pct:.1f}%)...")

        # 4. Insert Addresses
        f.write("\n-- 4. Addresses Data\n")
        num_addresses = len(addresses)
        for i in range(0, num_addresses, batch_size):
            batch = addresses[i : i + batch_size]
            rows = []
            for aid, cid, line, city, pcode, created_at in batch:
                ts_str = created_at.strftime("%Y-%m-%d %H:%M:%S%z")
                rows.append(
                    f"({aid}, {cid}, {sql_escape_string(line)}, {sql_escape_string(city)}, {sql_escape_string(pcode)}, '{ts_str}')"
                )
            f.write(
                "INSERT INTO addresses (id, customer_id, address_line, city, postal_code, created_at) VALUES\n  "
                + ",\n  ".join(rows)
                + ";\n"
            )
            written_records += len(batch)
            if (i + batch_size) % 50_000 < batch_size or (i + batch_size) >= num_addresses:
                pct = (written_records / total_records) * 100
                print(f"  Progress: {written_records:,}/{total_records:,} records written ({pct:.1f}%)...")

        f.write("COMMIT;\n")

    elapsed = time.time() - start_time
    print(f"File writing completed in {elapsed:.2f} seconds.")


def main() -> None:
    start_total = time.time()
    print("Starting legacy dataset generation with fixed seed...")
    rng = random.Random(DEFAULT_SEED)

    customers, _ = generate_customer_dataset(
        rng=rng,
        total_customers=TOTAL_CUSTOMERS,
        target_duplicate_groups=TARGET_DUPLICATE_GROUPS,
        num_null_emails=NUM_NULL_EMAILS,
        num_empty_emails=NUM_EMPTY_EMAILS,
    )

    orders, addresses = generate_orders_and_addresses(
        rng=rng,
        customers=customers,
        total_orders=TOTAL_ORDERS,
        total_addresses=TOTAL_ADDRESSES,
    )

    write_sql_dataset(
        output_path=OUTPUT_FILE_PATH,
        customers=customers,
        orders=orders,
        addresses=addresses,
        batch_size=BATCH_SIZE,
    )

    total_elapsed = time.time() - start_total
    print(f"All tasks completed successfully in {total_elapsed:.2f} seconds.")


if __name__ == "__main__":
    main()
