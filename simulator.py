#!/usr/bin/env python3
"""
Step 2: Smart meter data simulator for Smart Energy Grid Monitoring.

- At least 1000 meters with 10-digit meter_id (e.g. 1234567890)
- Reports every 5 minutes (configurable)
- Realistic usage: higher morning/evening, lower at night
- Publishes JSON to topic: energy/meters/{meter_id}
- Fields: meter_id, timestamp, power, voltage, current, frequency, energy

Usage (on your VM):

  # Terminal 1 — start subscriber first:
  python3 step1_subscriber.py

  # Terminal 2 — quick test (~5 min, 10 meters):
  python3 stepp2_simulator.y --duration 300 --meters 10 --interval 60

  # Terminal 2 — full 1-hour test (1000 meters, 5-minute interval):
  python3 step2_simulator.py --duration 3600 --meters 1000 --interval 300

Verify in PostgreSQL after the run:

  PGPASSWORD=smartgrid_secret psql -h localhost -U smartgrid -d smartgrid -c "
  SELECT COUNT(*) AS rows, COUNT(DISTINCT meter_id) AS meters,
         MIN(timestamp), MAX(timestamp) FROM energy_readings;"
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)

MQTT_HOST = os.getenv("MQTT_BROKER_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
MQTT_TOPIC_PREFIX = os.getenv("MQTT_TOPIC_PREFIX", "energy/meters")

DEFAULT_METERS = int(os.getenv("NUM_METERS", "1000"))
DEFAULT_INTERVAL = int(os.getenv("REPORT_INTERVAL_SECONDS", "300"))  # 5 minutes

# Hourly load profile (kW scale): low at night, peaks morning & evening
_HOURLY_PROFILE = np.array(
    [
        0.35, 0.30, 0.28, 0.27, 0.30, 0.45,  # 00-05 night
        0.70, 0.95, 1.10, 1.05, 0.90, 0.85,  # 06-11 morning
        0.88, 0.92, 0.90, 0.88, 0.95, 1.15,  # 12-17 afternoon
        1.35, 1.40, 1.25, 1.00, 0.75, 0.50,  # 18-23 evening
    ],
    dtype=np.float64,
)


def generate_meter_ids(count: int, seed: int = 42) -> list[str]:
    """Return `count` unique 10-digit numeric meter IDs."""
    if count < 1:
        raise ValueError("count must be at least 1")
    rng = np.random.default_rng(seed)
    ids: set[str] = set()
    while len(ids) < count:
        region = rng.integers(1, 10)  # first digit 1-9 (not zero-padded to 11 chars)
        tail = rng.integers(0, 1_000_000_000)
        meter_id = f"{region}{tail:09d}"
        if len(meter_id) == 10 and meter_id.isdigit():
            ids.add(meter_id)
    return sorted(ids)


def _seasonal_factor(ts: datetime) -> float:
    month = ts.month
    return 1.0 + 0.15 * math.cos((month - 1) * math.pi / 6)


def _meter_offset(meter_id: str) -> float:
    return 0.7 + (hash(meter_id) % 600) / 1000.0


def generate_reading(meter_id: str, ts: datetime | None = None) -> dict:
    """
    Build one JSON message with realistic electrical values.

    power: kW | voltage: V | current: A | frequency: Hz | energy: kWh (5-min interval)
    """
    if ts is None:
        ts = datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)

    hour = ts.hour + ts.minute / 60.0
    idx = int(hour) % 24
    frac = hour - int(hour)
    base_kw = (
        _HOURLY_PROFILE[idx] * (1 - frac)
        + _HOURLY_PROFILE[(idx + 1) % 24] * frac
    )
    base_kw *= _seasonal_factor(ts) * _meter_offset(meter_id)

    rng = np.random.default_rng(hash((meter_id, ts.isoformat())) % (2**32))
    power_kw = max(0.05, base_kw + rng.normal(0, 0.05) * base_kw)

    voltage = 230.0 + np.random.default_rng().normal(0, 2)
    current = (power_kw * 1000) / voltage
    frequency = 50.0 + np.random.default_rng().normal(0, 0.02)
    energy_kwh = power_kw * (5 / 60)  # kWh for a 5-minute interval

    return {
        "meter_id": meter_id,
        "timestamp": ts.isoformat(),
        "power": round(float(power_kw), 4),
        "voltage": round(float(voltage), 2),
        "current": round(float(current), 4),
        "frequency": round(float(frequency), 3),
        "energy": round(float(energy_kwh), 6),
    }


def publish_cycle(client: mqtt.Client, meter_ids: list[str]) -> int:
    """Publish one reading per meter to energy/meters/{meter_id}."""
    now = datetime.now(timezone.utc)
    published = 0
    for meter_id in meter_ids:
        payload = generate_reading(meter_id, now)
        topic = f"{MQTT_TOPIC_PREFIX}/{meter_id}"
        client.publish(topic, json.dumps(payload), qos=1)
        published += 1
    return published


def main():
    parser = argparse.ArgumentParser(
        description="Simulate smart meters and publish via MQTT (Step 2)",
    )
    parser.add_argument(
        "--duration",
        type=int,
        default=3600,
        help="Total run time in seconds (default: 3600 = 1 hour)",
    )
    parser.add_argument(
        "--meters",
        type=int,
        default=DEFAULT_METERS,
        help="Number of meters (default: 1000)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_INTERVAL,
        help="Seconds between publish cycles (default: 300 = 5 minutes)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible meter IDs",
    )
    args = parser.parse_args()

    if args.meters < 1000:
        log.warning(
            "Spec requires at least 1000 meters; you requested %d",
            args.meters,
        )

    meter_ids = generate_meter_ids(args.meters, seed=args.seed)
    log.info("Sample meter IDs: %s, %s, %s", meter_ids[0], meter_ids[1], meter_ids[-1])
    assert all(len(m) == 10 and m.isdigit() for m in meter_ids), "Invalid meter ID format"

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="energy-simulator-step2",
    )
    log.info("Connecting to MQTT broker at %s:%s", MQTT_HOST, MQTT_PORT)
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_start()

    log.info(
        "Publishing for %d meters every %ds, total duration %ds",
        len(meter_ids),
        args.interval,
        args.duration,
    )

    start = time.monotonic()
    cycles = 0
    total_messages = 0

    try:
        while time.monotonic() - start < args.duration:
            cycle_start = time.monotonic()
            n = publish_cycle(client, meter_ids)
            total_messages += n
            cycles += 1
            log.info("Cycle %d: published %d messages", cycles, n)

            elapsed = time.monotonic() - cycle_start
            sleep_time = max(0.0, args.interval - elapsed)
            if time.monotonic() - start + sleep_time >= args.duration:
                break
            time.sleep(sleep_time)
    finally:
        client.loop_stop()
        client.disconnect()

    log.info(
        "Finished: %d cycles, %d total messages (~%d meters x %d cycles)",
        cycles,
        total_messages,
        len(meter_ids),
        cycles,
    )
    log.info(
        "Verify storage: psql -h localhost -U postgres -d bda "
        "-c \"SELECT COUNT(*), COUNT(DISTINCT meter_id) FROM energy_readings;\""
    )


if __name__ == "__main__":
    main()
