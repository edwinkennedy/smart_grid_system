-- Step 4.4: Chunk distribution (for report screenshot)
SELECT hypertable_name, chunk_name, range_start, range_end
FROM timescaledb_information.chunks
WHERE hypertable_name = 'energy_readings'
ORDER BY range_start
LIMIT 15;


psql -h localhost -U postgres -d bda -c "SELECT hypertable_name, chunk_name, range_start, range_end
FROM timescaledb_information.chunks
WHERE hypertable_name = 'energy_readings';"

psql -h localhost -U postgres -d bda -c "SELECT hypertable_name, COUNT(*) AS chunk_count
FROM timescaledb_information.chunks
WHERE hypertable_name IN ('energy_readings', 'energy_readings_3h', 'energy_readings_week')
GROUP BY hypertable_name
ORDER BY hypertable_name;"
