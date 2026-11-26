import argparse
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from confluent_kafka import Producer
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

BOOTSTRAP = f"localhost:{os.getenv('KAFKA_EXTERNAL_PORT', '9094')}"
TOPIC = os.getenv("TOPIC_TRAFFIC_RAW", "traffic.raw")

SCENARIO_LOAD = {
    "s1_normal": 0.45,
    "s2_yogun": 0.8,
    "s3_bozulma": 0.6,
}

JUNCTIONS = {
    "J1": {"lanes": 8, "phase": 0.0},
    "J2": {"lanes": 6, "phase": 1.3},
    "J3": {"lanes": 6, "phase": 2.6},
}

LANE_CAPACITY = 12
FREE_SPEED = 13.9


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", default=os.getenv("SCENARIO", "s1_normal"),
                        choices=sorted(SCENARIO_LOAD))
    parser.add_argument("--control-mode", default=os.getenv("CONTROL_MODE", "adaptive"),
                        choices=["fixed", "adaptive"])
    parser.add_argument("--seed", type=int, default=int(os.getenv("SEED", "1")))
    parser.add_argument("--duration", type=int, default=600)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--run-id", default=None)
    return parser.parse_args()


def load_factor(scenario, junction_id, sim_time, rng):
    base = SCENARIO_LOAD[scenario]
    wave = 0.25 * math.sin(2 * math.pi * sim_time / 300 + JUNCTIONS[junction_id]["phase"])
    load = base + wave + rng.gauss(0, 0.04)
    if scenario == "s3_bozulma" and junction_id == "J2" and 180 <= sim_time < 420:
        load += 0.35
    return min(max(load, 0.02), 1.0)


def make_record(args, run_id, junction_id, sim_time, rng):
    lanes = JUNCTIONS[junction_id]["lanes"]
    load = load_factor(args.scenario, junction_id, sim_time, rng)
    vehicle_count = max(0, round(lanes * LANE_CAPACITY * load + rng.gauss(0, 2)))
    stop_ratio = min(1.0, max(0.0, load ** 1.6 + rng.gauss(0, 0.05)))
    queue_len = min(vehicle_count, round(vehicle_count * stop_ratio))
    moving = vehicle_count - queue_len
    if vehicle_count == 0:
        mean_speed = FREE_SPEED
    else:
        moving_speed = FREE_SPEED * (1 - 0.6 * load)
        mean_speed = moving * moving_speed / vehicle_count
    waiting_time_sum = queue_len * (5 + 40 * load) * (0.8 + 0.4 * rng.random())
    occupancy = min(100.0, 100 * load * (0.7 + 0.3 * rng.random()))
    return {
        "run_id": run_id,
        "scenario": args.scenario,
        "control_mode": args.control_mode,
        "seed": args.seed,
        "sim_time": float(sim_time),
        "event_ts_ms": int(time.time() * 1000),
        "junction_id": junction_id,
        "queue_len": int(queue_len),
        "vehicle_count": int(vehicle_count),
        "mean_speed": round(mean_speed, 2),
        "waiting_time_sum": round(waiting_time_sum, 1),
        "occupancy": round(occupancy, 1),
        "current_plan": "A",
    }


def main():
    args = parse_args()
    stats = {"ok": 0, "error": 0}

    def on_delivery(err, msg):
        stats["error" if err else "ok"] += 1

    rng = random.Random(args.seed)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    run_id = args.run_id or f"fake-{args.scenario}-{args.control_mode}-seed{args.seed}-{stamp}"
    producer = Producer({"bootstrap.servers": BOOTSTRAP, "linger.ms": 5})
    step = 1.0 / args.speed
    print(f"Başladı -> {TOPIC}: run_id={run_id}, süre={args.duration} sn, hız={args.speed}x")

    sent = 0
    next_tick = time.monotonic()
    try:
        for sim_time in range(args.duration):
            for junction_id in JUNCTIONS:
                record = make_record(args, run_id, junction_id, sim_time, rng)
                producer.produce(TOPIC, key=junction_id, value=json.dumps(record),
                                 on_delivery=on_delivery)
                sent += 1
            producer.poll(0)
            if sim_time % 30 == 0:
                print(f"sim_time={sim_time} gönderilen={sent}")
            next_tick += step
            delay = next_tick - time.monotonic()
            if delay > 0:
                time.sleep(delay)
    except KeyboardInterrupt:
        print("Durduruldu")
    finally:
        remaining = producer.flush(10)

    print(f"Bitti: üretilen={sent} teslim={stats['ok']} hata={stats['error']} kuyrukta={remaining}")
    return 0 if stats["ok"] == sent else 1


if __name__ == "__main__":
    sys.exit(main())
