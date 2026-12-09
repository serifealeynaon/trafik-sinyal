import argparse
import json
import os
import random
import time
from datetime import datetime, timezone
from pathlib import Path

from confluent_kafka import Producer
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

BOOTSTRAP = f"localhost:{os.getenv('KAFKA_EXTERNAL_PORT', '9094')}"
TOPIC = os.getenv("TOPIC_TRAFFIC_INDICATORS", "traffic.indicators")
WINDOW_MS = int(os.getenv("WINDOW_SECONDS", "10")) * 1000

PROFILES = {
    "J1": [(0, 2.0)],
    "J2": [(0, 2.0), (8, 13.0), (30, 5.0), (44, 1.5)],
    "J3": [(0, 3.0), (12, 7.5), (36, 2.5)],
}


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--windows", type=int, default=60)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=1)
    return parser.parse_args()


def queue_at(junction_id, index, rng):
    level = next(value for start, value in reversed(PROFILES[junction_id]) if index >= start)
    return max(0.0, level + rng.gauss(0, 0.6))


def make_indicator(run_id, junction_id, window_start, queue):
    window_end = window_start + WINDOW_MS
    return {
        "run_id": run_id,
        "junction_id": junction_id,
        "window_start": window_start,
        "window_end": window_end,
        "avg_queue": round(queue, 2),
        "avg_wait": round(queue * 9.5, 2),
        "avg_speed": round(max(0.5, 12.0 - queue * 0.7), 2),
        "avg_occupancy": round(min(100.0, queue * 4.2), 2),
        "record_count": WINDOW_MS // 1000,
        "min_event_ts_ms": window_start + 20,
        "max_event_ts_ms": window_end - 980,
        "spark_out_ts_ms": int(time.time() * 1000),
    }


def main():
    args = parse_args()
    rng = random.Random(args.seed)
    run_id = args.run_id or f"fake-indicators-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}"
    producer = Producer({"bootstrap.servers": BOOTSTRAP})
    first_window = int(time.time() * 1000) // WINDOW_MS * WINDOW_MS
    print(f"Başladı -> {TOPIC}: run_id={run_id}, pencere={args.windows}, aralık={args.interval} sn")

    for index in range(args.windows):
        window_start = first_window + index * WINDOW_MS
        queues = {}
        for junction_id in PROFILES:
            queues[junction_id] = queue_at(junction_id, index, rng)
            record = make_indicator(run_id, junction_id, window_start, queues[junction_id])
            producer.produce(TOPIC, key=junction_id, value=json.dumps(record))
        producer.poll(0)
        print(f"pencere {index:3d}  " + "  ".join(f"{j}={q:5.1f}" for j, q in queues.items()))
        time.sleep(args.interval)

    producer.flush(10)
    print("Bitti:", run_id)


if __name__ == "__main__":
    main()
