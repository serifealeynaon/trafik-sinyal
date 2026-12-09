import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import sumolib
import traci
from confluent_kafka import Consumer, Producer
from dotenv import load_dotenv

from signal_plans import SignalController, load_signal_plans

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

NET = ROOT / "sim" / "network" / "izmit.net.xml"
ROUTES = ROOT / "sim" / "output" / "routes"
JUNCTIONS = json.loads((ROOT / "sim" / "config" / "junctions.json").read_text(encoding="utf-8"))
SIGNAL_PLANS = ROOT / "sim" / "config" / "signal_plans.yaml"
BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP") or f"localhost:{os.getenv('KAFKA_EXTERNAL_PORT', '9094')}"
TOPIC_RAW = os.getenv("TOPIC_TRAFFIC_RAW", "traffic.raw")
TOPIC_COMMANDS = os.getenv("TOPIC_SIGNAL_COMMANDS", "signal.commands")
TOPIC_APPLIED = os.getenv("TOPIC_SIGNAL_APPLIED", "signal.applied")
MAX_SIM_TIME = 3600


def now_ms():
    return int(time.time() * 1000)


def make_sink(kind):
    if kind == "stdout":
        return (lambda topic, record: print(json.dumps(record), flush=True)), (lambda: None)
    producer = Producer({"bootstrap.servers": BOOTSTRAP, "linger.ms": 5})

    def send(topic, record):
        producer.produce(topic, key=record["junction_id"], value=json.dumps(record))
        producer.poll(0)

    return send, (lambda: producer.flush(10))


class CommandFeed:
    def __init__(self, run_id):
        self.run_id = run_id
        self.consumer = Consumer({
            "bootstrap.servers": BOOTSTRAP,
            "group.id": f"sim-runner-{run_id}",
            "auto.offset.reset": "latest",
            "enable.auto.commit": True,
        })
        self.consumer.subscribe([TOPIC_COMMANDS])

    def poll(self):
        commands = []
        for message in self.consumer.consume(num_messages=100, timeout=0):
            if message.error():
                print("Komut okunamadı:", message.error(), file=sys.stderr)
                continue
            try:
                command = json.loads(message.value())
            except ValueError:
                print("Geçersiz komut mesajı atlandı", file=sys.stderr)
                continue
            if command.get("run_id") == self.run_id:
                commands.append(command)
        return commands

    def close(self):
        self.consumer.close()


def apply_commands(feed, controller, run_id, send):
    sim_time = traci.simulation.getTime()
    applied = 0
    for command in feed.poll():
        junction_id, plan_id = command.get("junction_id"), command.get("plan_id")
        if not controller.accepts(junction_id, plan_id):
            print(f"Bilinmeyen kavşak veya plan atlandı: {junction_id}/{plan_id}", file=sys.stderr)
            continue
        if controller.current[junction_id] == plan_id:
            continue
        controller.apply(junction_id, plan_id)
        send(TOPIC_APPLIED, {
            "command_id": command.get("command_id"),
            "run_id": run_id,
            "junction_id": junction_id,
            "plan_id": plan_id,
            "source_event_ts_ms": command.get("source_event_ts_ms"),
            "sim_time": sim_time,
            "applied_ts_ms": now_ms(),
        })
        print(f"{junction_id}: plan {plan_id} uygulandı (t={sim_time:.0f} sn, {command.get('level')})", file=sys.stderr)
        applied += 1
    return applied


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
    parser.add_argument("--control", choices=["fixed", "adaptive"], default=os.getenv("CONTROL_MODE", "fixed"))
    parser.add_argument("--seed", type=int, default=int(os.getenv("SEED", "1")))
    parser.add_argument("--end", type=int, default=MAX_SIM_TIME)
    parser.add_argument("--speed", type=float, default=float(os.getenv("SIM_SPEED", "5")))
    parser.add_argument("--sink", choices=["kafka", "stdout"], default="kafka")
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()

    run_id = f"{args.scenario}-{args.control}-seed{args.seed}-{datetime.now():%Y%m%dT%H%M%S}"
    adaptive = args.control == "adaptive"
    cmd = [
        sumolib.checkBinary("sumo"),
        "-n", str(NET),
        "-r", str(ROUTES / f"{args.scenario}.rou.xml"),
        "--seed", str(args.seed),
        "--no-step-log", "true",
        "--no-warnings", "true",
    ]
    if args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        cmd += [
            "--tripinfo-output", str(args.output_dir / "tripinfo.xml"),
            "--summary-output", str(args.output_dir / "summary.xml"),
        ]
    controller = SignalController(load_signal_plans(SIGNAL_PLANS), JUNCTIONS)
    send, close = make_sink(args.sink)
    feed = CommandFeed(run_id) if adaptive else None
    applied = 0
    started = time.time()
    traci.start(cmd)
    try:
        if adaptive:
            controller.install()
        while traci.simulation.getMinExpectedNumber() > 0 and traci.simulation.getTime() < args.end:
            traci.simulationStep()
            sim_time = traci.simulation.getTime()
            if args.speed > 0:
                delay = started + sim_time / args.speed - time.time()
                if delay > 0:
                    time.sleep(delay)
            if adaptive:
                applied += apply_commands(feed, controller, run_id, send)
            for junction_id, tls_id in JUNCTIONS.items():
                send(TOPIC_RAW, {
                    "run_id": run_id,
                    "scenario": args.scenario,
                    "control_mode": args.control,
                    "seed": args.seed,
                    "sim_time": sim_time,
                    "event_ts_ms": now_ms(),
                    "junction_id": junction_id,
                    **read_junction(tls_id),
                    "current_plan": controller.current[junction_id],
                })
        sim_end = traci.simulation.getTime()
    finally:
        traci.close()
        if feed:
            feed.close()
        close()
    if args.output_dir:
        write_run_info(args, run_id, sim_end, applied, time.time() - started)
    print(f"Bitti: {run_id} (t={sim_end:.0f} sn, uygulanan komut={applied})", file=sys.stderr)


def write_run_info(args, run_id, sim_end, applied, wall_s):
    info = {
        "run_id": run_id,
        "scenario": args.scenario,
        "control_mode": args.control,
        "seed": args.seed,
        "speed": args.speed,
        "sim_end_s": sim_end,
        "wall_time_s": round(wall_s, 1),
        "applied_commands": applied,
        "finished_at": datetime.now().isoformat(timespec="seconds"),
    }
    (args.output_dir / "run.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
