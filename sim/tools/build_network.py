import argparse
import subprocess
import urllib.request
from pathlib import Path

import sumolib

ROOT = Path(__file__).resolve().parents[2]
NET_DIR = ROOT / "sim" / "network"
OSM = NET_DIR / "izmit.osm"
NET = NET_DIR / "izmit.net.xml"
BBOX = (29.9510, 40.7600, 29.9650, 40.7700)


def download_osm():
    w, s, e, n = BBOX
    url = f"https://api.openstreetmap.org/api/0.6/map?bbox={w},{s},{e},{n}"
    req = urllib.request.Request(url, headers={"User-Agent": "trafik-sinyal-student-project"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        OSM.write_bytes(resp.read())
    print("OSM indirildi:", OSM)


def convert():
    w, s, e, n = BBOX
    cmd = [
        sumolib.checkBinary("netconvert"),
        "--osm-files", OSM.relative_to(ROOT).as_posix(),
        "-o", NET.relative_to(ROOT).as_posix(),
        "--keep-edges.in-geo-boundary", f"{w},{s},{e},{n}",
        "--keep-edges.by-vclass", "passenger",
        "--geometry.remove", "--roundabouts.guess", "--junctions.join",
        "--tls.guess-signals", "--tls.discard-simple", "--tls.join",
        "--output.street-names", "--no-warnings",
    ]
    subprocess.run([str(c) for c in cmd], check=True, cwd=ROOT)
    print("Ağ üretildi:", NET)
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="OSM verisini yeniden indir")
    args = parser.parse_args()
    NET_DIR.mkdir(parents=True, exist_ok=True)
    if args.refresh or not OSM.exists():
        download_osm()
    convert()


if __name__ == "__main__":
    main()