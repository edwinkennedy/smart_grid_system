psql -h localhost -U postgres -d bda -c "
SELECT hypertable_name,
       COUNT(*) FILTER (WHERE is_compressed) AS compressed_chunks,
       COUNT(*) AS total_chunks
FROM timescaledb_information.chunks
WHERE hypertable_name = 'energy_readings_3h'
GROUP BY hypertable_name;"



psql -h localhost -U postgres -d bda -c "
SELECT hypertable_name,
       COUNT(*) FILTER (WHERE is_compressed) AS compressed_chunks,
       COUNT(*) AS total_chunks
FROM timescaledb_information.chunks
WHERE hypertable_name = 'energy_readings_week'
GROUP BY hypertable_name;"


psql -h localhost -U postgres -d bda -c "
SELECT hypertable_name,
       COUNT(*) FILTER (WHERE is_compressed) AS compressed_chunks,
       COUNT(*) AS total_chunks
FROM timescaledb_information.chunks
WHERE hypertable_name = 'energy_readings'
GROUP BY hypertable_name;"


psql -h localhost -U postgres -d bda -c "
SELECT hypertable_name,
       pg_size_pretty(hypertable_size(format('%I', hypertable_name)::regclass)) AS total_size
FROM timescaledb_information.hypertables
WHERE hypertable_name IN ('energy_readings', 'energy_readings_3h', 'energy_readings_week')
ORDER BY hypertable_name;" | tee ~/Documents/BDA_Project/compression_sizes_after.txt