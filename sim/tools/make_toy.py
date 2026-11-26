"""Adım 1: Deneme amaçlı küçük bir SUMO ağı üretir (3x3 sinyalize kavşak, rastgele trafik).

Çıktılar sim/output/toy/ altına yazılır (git'e girmez).
"""
import os
import subprocess
import sys
from pathlib import Path

import sumo  # eclipse-sumo paketi
import sumolib

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "sim" / "output" / "toy"
RANDOM_TRIPS = Path(sumo.SUMO_HOME) / "tools" / "randomTrips.py"


def run(cmd):
    print(">", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    net = OUT / "toy.net.xml"
    run([sumolib.checkBinary("netgenerate"), "--grid", "--grid.number=3", "--grid.length=200",
         "-j", "traffic_light", "-L", "2", "-o", net])
    env_home = os.environ.get("SUMO_HOME") or sumo.SUMO_HOME
    os.environ["SUMO_HOME"] = env_home
    run([sys.executable, RANDOM_TRIPS, "-n", net, "-e", "300", "-p", "2",
         "--seed", "1", "-o", OUT / "toy.trips.xml", "-r", OUT / "toy.rou.xml", "--validate"])
    print("Hazır:", OUT)


if __name__ == "__main__":
    main()