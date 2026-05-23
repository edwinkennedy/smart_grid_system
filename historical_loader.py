#!/usr/bin/env python3
"""
Step 3.2: Load 4 weeks of historical smart-meter data (~8,064,000 rows).

Uses the same 1000 ten-digit meter IDs and 5-minute intervals as step2_simulator.
Data is written via PostgreSQL COPY for speed.

Usage:
    python3 step3_historical_loader.py              # truncate + load 4 weeks
    python3 step3_historical_loader.py --no-truncate  # append (not recommended)

Expected rows: 1000 meters x 12/hour x 24 hours x 28 days = 8,064,000
"""
from __future__ import annotations

import argparse
import io
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

from simulator import generate_meter_ids, generate_reading

load_dotenv(Path(__file__).resolve().parent / ".env")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

POSTGRES_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5432")),
    "dbname": os.getenv("POSTGRES_DB", "bda"),
    "user": os.getenv("POSTGRES_USER", "postgres"),
    "password": os.getenv("POSTGRES_PASSWORD", "Edwin20@!?"),
}

BATCH_TIMESTAMPS = 20  # flush every 20 x 5-min intervals (x 1000 meters per flush)


def row_line(reading: dict) -> str:
    ts = reading["timestamp"]
    ts_str = ts if isinstance(ts, str) else ts.isoformat()
    return (
        f"{reading['meter_id']}\t{ts_str}\t{reading['power']}\t{reading['voltage']}\t"
        f"{reading['current']}\t{reading['frequency']}\t{reading['energy']}\n"
    )


def copy_buffer(conn, buffer: io.StringIO):
    buffer.seek(0)
    with conn.cursor() as cur:
        cur.copy_expert(
            """
            COPY energy_readings (
                meter_id, timestamp, power, voltage, current, frequency, energy
            ) FROM STDIN WITH (FORMAT text, DELIMITER E'\\t')
            """,
            buffer,
        )
    conn.commit()


def load_weeks(weeks: int, meters: int, truncate: bool):
    meter_ids = generate_meter_ids(meters, seed=42)
    expected = meters * 12 * 24 * 7 * weeks
    log.info("Target rows: %d (%d meters, %d weeks)", expected, meters, weeks)

    conn = psycopg2.connect(**POSTGRES_CONFIG)
    if truncate:
        log.info("Truncating energy_readings …")
        with conn.cursor() as cur:
            cur.execute("TRUNCATE energy_readings")
        conn.commit()

    end = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    end -= timedelta(minutes=end.minute % 5)
    start = end - timedelta(weeks=weeks)
    interval = timedelta(minutes=5)

    ts = start
    row_count = 0
    buffer = io.StringIO()
    stamp_batches = 0
    t0 = time.perf_counter()

    while ts <= end:
        for meter_id in meter_ids:
            buffer.write(row_line(generate_reading(meter_id, ts)))
            row_count += 1
        ts += interval
        stamp_batches += 1

        if stamp_batches >= BATCH_TIMESTAMPS:
            copy_buffer(conn, buffer)
            buffer = io.StringIO()
            stamp_batches = 0
            log.info("Loaded %d rows so far (%.1f min)", row_count, (time.perf_counter() - t0) / 60)

    if buffer.tell() > 0:
        copy_buffer(conn, buffer)

    conn.close()
    elapsed = time.perf_counter() - t0
    log.info("Done: %d rows in %.1f minutes", row_count, elapsed / 60)


def main():
    parser = argparse.ArgumentParser(description="Step 3 historical data loader")
    parser.add_argument("--weeks", type=int, default=4)
    parser.add_argument("--meters", type=int, default=1000)
    parser.add_argument(
        "--no-truncate",
        action="store_true",
        help="Append instead of clearing table first",
    )
    args = parser.parse_args()
    load_weeks(args.weeks, args.meters, truncate=not args.no_truncate)


if __name__ == "__main__":
    main()
