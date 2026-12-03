import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import sumolib
import traci
from confluent_kafka import Producer
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

NET = ROOT / "sim" / "network" / "izmit.net.xml"
ROUTES = ROOT / "sim" / "output" / "routes"
JUNCTIONS = json.loads((ROOT / "sim" / "config" / "junctions.json").read_text(encoding="utf-8"))
BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP") or f"localhost:{os.getenv('KAFKA_EXTERNAL_PORT', '9094')}"
TOPIC_RAW = os.getenv("TOPIC_TRAFFIC_RAW", "traffic.raw")
FIXED_PLAN = "A"


def make_sink(kind):
    if kind == "stdout":
        return (lambda record: print(json.dumps(record), flush=True)), (lambda: None)
    producer = Producer({"bootstrap.servers": BOOTSTRAP, "linger.ms": 5})

    def send(record):
        producer.produce(TOPIC_RAW, key=record["junction_id"], value=json.dumps(record))
        producer.poll(0)

    return send, (lambda: producer.flush(10))


def read_junction(tls_id):
    lanes = sorted(set(traci.trafficlight.getControlledLanes(tls_id)))
    counts = [traci.lane.getLastStepVehicleNumber(lane) for lane in lanes]
    speeds = [traci.lane.getLastStepMeanSpeed(lane) for lane, c in zip(lanes, counts) if c > 0]
    return {
        "queue_len": sum(traci.lane.getLastStepHaltingNumber(lane) for lane in lanes),
        "vehicle_count": sum(counts),
        "mean_speed": round(sum(speeds) / len(speeds), 2) if speeds else 0.0,
        "waiting_time_sum": round(sum(traci.lane.getWaitingTime(lane) for lane in lanes), 1),
        "occupancy": round(100 * sum(traci.lane.getLastStepOccupancy(lane) for lane in lanes) / len(lanes), 1),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", default=os.getenv("SCENARIO", "s1_normal"))
    parser.add_argument("--control", default=os.getenv("CONTROL_MODE", "fixed"))
    parser.add_argument("--seed", type=int, default=int(os.getenv("SEED", "1")))
    parser.add_argument("--end", type=int, default=900)
    parser.add_argument("--speed", type=float, default=float(os.getenv("SIM_SPEED", "5")))
    parser.add_argument("--sink", choices=["kafka", "stdout"], default="kafka")
    args = parser.parse_args()

    run_id = f"{args.scenario}-{args.control}-seed{args.seed}-{datetime.now():%Y%m%dT%H%M}"
    cmd = [
        sumolib.checkBinary("sumo"),
        "-n", str(NET),
        "-r", str(ROUTES / f"{args.scenario}.rou.xml"),
        "--seed", str(args.seed),
        "--no-step-log", "true",
        "--no-warnings", "true",
    ]
    send, close = make_sink(args.sink)
    started = time.time()
    traci.start(cmd)
    try:
        while traci.simulation.getTime() < args.end:
            traci.simulationStep()
            sim_time = traci.simulation.getTime()
            if args.speed > 0:
                delay = started + sim_time / args.speed - time.time()
                if delay > 0:
                    time.sleep(delay)
            for junction_id, tls_id in JUNCTIONS.items():
                send({
                    "run_id": run_id,
                    "scenario": args.scenario,
                    "control_mode": args.control,
                    "seed": args.seed,
                    "sim_time": sim_time,
                    "event_ts_ms": int(time.time() * 1000),
                    "junction_id": junction_id,
                    **read_junction(tls_id),
                    "current_plan": FIXED_PLAN,
                })
    finally:
        traci.close()
        close()
    print("Bitti:", run_id, file=sys.stderr)


if __name__ == "__main__":
    main()
