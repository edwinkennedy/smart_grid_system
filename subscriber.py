#!/usr/bin/env python3
"""
Step 1: MQTT subscriber for Smart Energy Grid Monitoring.

- Subscribes to topic: energy/meters/#
- Stores JSON payloads in PostgreSQL table: energy_readings
- Fields: meter_id, timestamp, power, voltage, current, frequency, energy

Usage (on your VM):
    cd ~/bigDataEssentials
    python3 step1_subscriber.py

Requires: paho-mqtt, psycopg2-binary, python-dotenv
Optional: .env file (see .env.example)
"""
from __future__ import annotations

import json
import logging
import os
import signal
import sys
from datetime import datetime
from pathlib import Path

import paho.mqtt.client as mqtt
import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_batch

# Load .env from this script's directory
load_dotenv(Path(__file__).resolve().parent / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)

# --- Configuration ---
MQTT_HOST = os.getenv("MQTT_BROKER_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
MQTT_TOPIC = "energy/meters/#"

POSTGRES_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5432")),
    "dbname": os.getenv("POSTGRES_DB", "bda"),
    "user": os.getenv("POSTGRES_USER", "postgres"),
    "password": os.getenv("POSTGRES_PASSWORD", "Edwin20@!?"),
}

BATCH_SIZE = 100

INSERT_SQL = """
INSERT INTO energy_readings (
    meter_id, timestamp, power, voltage, current, frequency, energy
) VALUES (
    %(meter_id)s, %(timestamp)s, %(power)s, %(voltage)s,
    %(current)s, %(frequency)s, %(energy)s
)
"""

_buffer: list[dict] = []
_db_conn = None

REQUIRED_FIELDS = (
    "meter_id",
    "timestamp",
    "power",
    "voltage",
    "current",
    "frequency",
    "energy",
)


def connect_database():
    conn = psycopg2.connect(**POSTGRES_CONFIG)
    log.info(
        "Connected to PostgreSQL at %s:%s/%s",
        POSTGRES_CONFIG["host"],
        POSTGRES_CONFIG["port"],
        POSTGRES_CONFIG["dbname"],
    )
    return conn


def flush_buffer():
    global _buffer
    if not _buffer:
        return
    with _db_conn.cursor() as cur:
        execute_batch(cur, INSERT_SQL, _buffer, page_size=BATCH_SIZE)
    _db_conn.commit()
    log.info("Inserted %d row(s) into energy_readings", len(_buffer))
    _buffer.clear()


def parse_payload(raw: bytes) -> dict | None:
    """Parse and validate incoming JSON message."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        log.error("Invalid JSON: %s", exc)
        return None

    missing = [f for f in REQUIRED_FIELDS if f not in data]
    if missing:
        log.error("Missing fields: %s", ", ".join(missing))
        return None

    # Normalize timestamp for PostgreSQL TIMESTAMPTZ
    ts = data["timestamp"]
    if isinstance(ts, str):
        data["timestamp"] = datetime.fromisoformat(ts.replace("Z", "+00:00"))

    return data


def on_connect(client, userdata, flags, reason_code, properties=None):
    client.subscribe(MQTT_TOPIC)
    log.info("Subscribed to %s (reason_code=%s)", MQTT_TOPIC, reason_code)


def on_message(client, userdata, msg):
    record = parse_payload(msg.payload)
    if record is None:
        return

    _buffer.append(record)
    if len(_buffer) >= BATCH_SIZE:
        flush_buffer()


def shutdown(signum=None, frame=None):
    log.info("Shutting down…")
    flush_buffer()
    if _db_conn:
        _db_conn.close()
    sys.exit(0)


def main():
    global _db_conn

    _db_conn = connect_database()

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="energy-subscriber-step1",
    )
    client.on_connect = on_connect
    client.on_message = on_message

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    log.info("Connecting to MQTT broker at %s:%s", MQTT_HOST, MQTT_PORT)
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    log.info("Waiting for messages on %s … (Ctrl+C to stop)", MQTT_TOPIC)
    client.loop_forever()


if __name__ == "__main__":
    main()
