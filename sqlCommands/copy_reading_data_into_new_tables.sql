-- Step 4.2: Copy identical data from energy_readings (faster than regenerating)
-- Run each block separately; each may take several minutes.
psql -h localhost -U postgres -d bda -c "
TRUNCATE energy_readings_3h;
INSERT INTO energy_readings_3h
SELECT * FROM energy_readings;
"

psql -h localhost -U postgres -d bda -c "TRUNCATE energy_readings_week;
INSERT INTO energy_readings_week
SELECT * FROM energy_readings;"

-- Verify row counts match
SELECT 'energy_readings' AS tbl, COUNT(*) FROM energy_readings
UNION ALL
SELECT 'energy_readings_3h', COUNT(*) FROM energy_readings_3h
UNION ALL
SELECT 'energy_readings_week', COUNT(*) FROM energy_readings_week;
