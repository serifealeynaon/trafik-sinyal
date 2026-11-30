import argparse
import json
import os
import time
from datetime import datetime
from pathlib import Path

import sumolib
import traci

ROOT = Path(__file__).resolve().parents[1]
NET = ROOT / "sim" / "network" / "izmit.net.xml"
ROUTES = ROOT / "sim" / "output" / "routes"
JUNCTIONS = json.loads((ROOT / "sim" / "config" / "junctions.json").read_text(encoding="utf-8"))
FIXED_PLAN = "A"


def read_junction(tls_id):
    lanes = sorted(set(traci.trafficlight.getControlledLanes(tls_id)))
    counts = [traci.lane.getLastStepVehicleNumber(lane) for lane in lanes]
    speeds = [traci.lane.getLastStepMeanSpeed(lane) for lane, c in zip(lanes, counts) if c > 0]
    return {
        "queue_len": sum(traci.lane.getLastStepHaltingNumber(lane) for lane in lanes),
        "vehicle_count": sum(counts),
        "mean_speed": round(sum(speeds) / len(speeds), 2) if speeds else 0.0,
        "waiting_time_sum": round(sum(traci.lane.getWaitingTime(lane) for lane in lanes), 1),
        "occupancy": round(100 * sum(traci.lane.getLastStepOccupancy(lane) for lane in lanes) / len(lanes), 1),    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", default=os.getenv("SCENARIO", "s1_normal"))
    parser.add_argument("--control", default=os.getenv("CONTROL_MODE", "fixed"))
    parser.add_argument("--seed", type=int, default=int(os.getenv("SEED", "1")))
    parser.add_argument("--end", type=int, default=900)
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
    traci.start(cmd)
    try:
        while traci.simulation.getTime() < args.end:
            traci.simulationStep()
            sim_time = traci.simulation.getTime()
            for junction_id, tls_id in JUNCTIONS.items():
                record = {
                    "run_id": run_id,
                    "scenario": args.scenario,
                    "control_mode": args.control,
                    "seed": args.seed,
                    "sim_time": sim_time,
                    "event_ts_ms": int(time.time() * 1000),
                    "junction_id": junction_id,
                    **read_junction(tls_id),
                    "current_plan": FIXED_PLAN,
                }
                print(json.dumps(record), flush=True)
    finally:
        traci.close()


if __name__ == "__main__":
    main()