import argparse
import subprocess
from pathlib import Path

import sumolib

ROOT = Path(__file__).resolve().parents[1]
NET = ROOT / "sim" / "network" / "izmit.net.xml"
ROUTES = ROOT / "sim" / "output" / "routes"
RESULTS = ROOT / "results"
SCENARIOS = ["s1_normal", "s2_yogun", "s3_bozulma"]
SEEDS = [1, 2, 3]
MAX_TIME = 3600


def run_fixed(scenario, seed):
    out = RESULTS / f"{scenario}-fixed-seed{seed}"
    out.mkdir(parents=True, exist_ok=True)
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
    print("Tamam:", out.name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenarios", nargs="+", default=SCENARIOS)
    parser.add_argument("--seeds", nargs="+", type=int, default=SEEDS)
    args = parser.parse_args()
    for scenario in args.scenarios:
        for seed in args.seeds:
            run_fixed(scenario, seed)


if __name__ == "__main__":
    main()
