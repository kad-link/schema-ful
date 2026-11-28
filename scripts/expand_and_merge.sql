-- =============================================================================
-- expand_and_merge.sql
-- Zero-Downtime Migration: Expand & Merge Customer Duplicates
-- =============================================================================

\echo '--- [STEP 1] Expanding schema: adding nullable normalized_email column ---'
ALTER TABLE customers ADD COLUMN IF NOT EXISTS normalized_email VARCHAR(255);

\echo '--- [STEP 2] Quarantining NULL and empty/whitespace legacy emails ---'
UPDATE customers 
SET normalized_email = 'missing_' || id || '@quarantine.local'
WHERE (email IS NULL OR trim(email) = '')
  AND normalized_email IS NULL;

\echo '--- [STEP 3] Backfilling valid legacy emails in lowercase trimmed format ---'
UPDATE customers 
SET normalized_email = lower(trim(email))
WHERE normalized_email IS NULL;

\echo '--- [STEP 4] Relinking Orders foreign keys to earliest canonical Customer ID ---'
WITH duplicates AS (
    SELECT id, 
           FIRST_VALUE(id) OVER (PARTITION BY normalized_email ORDER BY created_at ASC, id ASC) AS canonical_id
    FROM customers
),
conflicts AS (
    SELECT id AS duplicate_id, canonical_id 
    FROM duplicates 
    WHERE id <> canonical_id
)
UPDATE orders o
SET customer_id = c.canonical_id
FROM conflicts c
WHERE o.customer_id = c.duplicate_id;

\echo '--- [STEP 5] Relinking Addresses foreign keys to earliest canonical Customer ID ---'
WITH duplicates AS (
    SELECT id, 
           FIRST_VALUE(id) OVER (PARTITION BY normalized_email ORDER BY created_at ASC, id ASC) AS canonical_id
    FROM customers
),
conflicts AS (
    SELECT id AS duplicate_id, canonical_id 
    FROM duplicates 
    WHERE id <> canonical_id
)
UPDATE addresses a
SET customer_id = c.canonical_id
FROM conflicts c
WHERE a.customer_id = c.duplicate_id;

\echo '--- [STEP 6] Removing duplicate customer parent rows ---'
WITH duplicates AS (
    SELECT id, 
           ROW_NUMBER() OVER (PARTITION BY normalized_email ORDER BY created_at ASC, id ASC) AS rn
    FROM customers
)
DELETE FROM customers 
WHERE id IN (SELECT id FROM duplicates WHERE rn > 1);

\echo '--- [STEP 7] Building UNIQUE INDEX CONCURRENTLY (zero write blocking) ---'
-- Notice: CREATE INDEX CONCURRENTLY cannot run inside a multi-command transaction block.
CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS uq_customers_normalized_email_idx 
ON customers (normalized_email);

\echo '--- [STEP 8] Attaching unique constraint using existing index and enforcing NOT NULL ---'
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'uq_customers_normalized_email'
    ) THEN
        ALTER TABLE customers 
        ADD CONSTRAINT uq_customers_normalized_email 
        UNIQUE USING INDEX uq_customers_normalized_email_idx;
    END IF;
END $$;

ALTER TABLE customers ALTER COLUMN normalized_email SET NOT NULL;

\echo '--- [SUCCESS] Zero-downtime migration completed successfully! ---'
