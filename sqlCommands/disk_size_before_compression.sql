psql -h localhost -U postgres -d bda -c "
SELECT hypertable_name,
       pg_size_pretty(hypertable_size(format('%I', hypertable_name)::regclass)) AS total_size
FROM timescaledb_information.hypertables
WHERE hypertable_name IN ('energy_readings', 'energy_readings_3h', 'energy_readings_week')
ORDER BY hypertable_name;" | tee ~/Documents/BDA_Project/disk_size_before_compression.txt