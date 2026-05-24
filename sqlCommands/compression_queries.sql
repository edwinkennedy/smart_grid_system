-- Step 5: Compression policies for all three hypertables
ALTER TABLE energy_readings SET (
    timescaledb.compress,
    timescaledb.compress_orderby = 'timestamp DESC'
);
SELECT add_compression_policy('energy_readings', INTERVAL '24 hours');

ALTER TABLE energy_readings_3h SET (
    timescaledb.compress,
    timescaledb.compress_orderby = 'timestamp DESC'
);
SELECT add_compression_policy('energy_readings_3h', INTERVAL '24 hours');

ALTER TABLE energy_readings_week SET (
    timescaledb.compress,
    timescaledb.compress_orderby = 'timestamp DESC'
);
SELECT add_compression_policy('energy_readings_week', INTERVAL '24 hours');

-- Manually compress eligible chunks (run after data load)
SELECT compress_chunk(i, if_not_compressed => true)
FROM show_chunks('energy_readings') i;

SELECT compress_chunk(i, if_not_compressed => true)
FROM show_chunks('energy_readings_3h') i;

SELECT compress_chunk(i, if_not_compressed => true)
FROM show_chunks('energy_readings_week') i;
