-- =============================================================================
-- inspect_locks.sql
-- Real-time PostgreSQL lock diagnostic query for zero-downtime migrations
-- =============================================================================

SELECT 
    l.locktype,
    l.relation::regclass AS table_name,
    l.mode AS lock_mode,
    l.granted,
    a.pid,
    a.usename,
    a.state,
    age(now(), a.query_start) AS duration,
    left(a.query, 65) AS query_sample
FROM pg_locks l
JOIN pg_stat_activity a ON l.pid = a.pid
WHERE l.relation::regclass::text IN ('customers', 'orders', 'addresses')
  AND a.pid <> pg_backend_pid()
ORDER BY l.granted DESC, duration DESC;
