-- Step 4.1: Create two additional hypertables (spec)
psql -h localhost -U postgres -d bda -c "
CREATE TABLE energy_readings_3h (LIKE energy_readings INCLUDING ALL);"

psql -h localhost -U postgres -d bda -c "
CREATE TABLE energy_readings_week (LIKE energy_readings INCLUDING ALL);"

psql -h localhost -U postgres -d bda -c "SELECT create_hypertable(
    'energy_readings_3h',
    'timestamp',
    chunk_time_interval => INTERVAL '3 hours',
    if_not_exists => TRUE
);"

psql -h localhost -U postgres -d bda -c "SELECT create_hypertable(
    'energy_readings_week',
    'timestamp',
    chunk_time_interval => INTERVAL '1 week',
    if_not_exists => TRUE
);"

-- Verify all three hypertables
psql -h localhost -U postgres -d bda -c "
SELECT h.hypertable_name,
       (SELECT COUNT(*) FROM timescaledb_information.chunks c
        WHERE c.hypertable_name = h.hypertable_name) AS chunk_count
FROM timescaledb_information.hypertables h
WHERE h.hypertable_name IN ('energy_readings', 'energy_readings_3h', 'energy_readings_week')
ORDER BY h.hypertable_name;"





psql -h localhost -U postgres -d bda -c "