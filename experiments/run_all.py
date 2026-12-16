import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import sumolib
from confluent_kafka.admin import AdminClient
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

NET = ROOT / "sim" / "network" / "izmit.net.xml"
ROUTES = ROOT / "sim" / "output" / "routes"
RUNNER = ROOT / "sim" / "runner.py"
RESULTS = ROOT / "results"
SCENARIOS = ["s1_normal", "s2_yogun", "s3_bozulma"]
MODES = ["fixed", "adaptive"]
SEEDS = [1, 2, 3]
MAX_TIME = 3600
BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP") or f"localhost:{os.getenv('KAFKA_EXTERNAL_PORT', '9094')}"


def run_fixed(scenario, seed, out):
    cmd = [
        sumolib.checkBinary("sumo"),
        "-n", NET,
        "-r", ROUTES / f"{scenario}.rou.xml",
        "--seed", seed,
        "--end", MAX_TIME,
        "--tripinfo-output", out / "tripinfo.xml",
        "--summary-output", out / "summary.xml",
        "--no-step-log", "true",
        "--no-warnings", "true",
    ]
    subprocess.run([str(c) for c in cmd], check=True)


def run_adaptive(scenario, seed, out, speed):
    cmd = [
        sys.executable, RUNNER,
        "--scenario", scenario,
        "--control", "adaptive",
        "--seed", seed,
        "--end", MAX_TIME,
        "--speed", speed,
        "--output-dir", out,
    ]
    subprocess.run([str(c) for c in cmd], check=True)


def check_kafka():
    try:
        AdminClient({"bootstrap.servers": BOOTSTRAP}).list_topics(timeout=5)
    except Exception as exc:
        raise SystemExit(f"Kafka'ya bağlanılamadı ({BOOTSTRAP}): {exc}. Önce 'docker compose up -d' çalıştırın.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=SCENARIOS)
    parser.add_argument("--modes", nargs="+", choices=MODES, default=["fixed"])
    parser.add_argument("--seeds", nargs="+", type=int, default=SEEDS)
    parser.add_argument("--speed", type=float, default=2.0)
    parser.add_argument("--pause", type=float, default=15.0)
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args()

    if "adaptive" in args.modes:
        check_kafka()
    runs = [(m, s, seed) for m in args.modes for s in args.scenarios for seed in args.seeds]
    for index, (mode, scenario, seed) in enumerate(runs, start=1):
        out = RESULTS / f"{scenario}-{mode}-seed{seed}"
        if args.skip_existing and (out / "tripinfo.xml").exists() and (out / "summary.xml").exists():
            print(f"[{index}/{len(runs)}] Atlandı: {out.name}")
            continue
        work = RESULTS / ".partial" / out.name
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        print(f"[{index}/{len(runs)}] Başladı: {out.name}", flush=True)
        started = time.time()
        if mode == "fixed":
            run_fixed(scenario, seed, work)
            work.rename(out)
        else:
            run_adaptive(scenario, seed, work, args.speed)
            work.rename(out)
            if index < len(runs):
                time.sleep(args.pause)
        print(f"[{index}/{len(runs)}] Tamam: {out.name} ({time.time() - started:.0f} sn)", flush=True)


if __name__ == "__main__":
    main()
