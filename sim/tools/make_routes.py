from pathlib import Path

import sumolib

ROOT = Path(__file__).resolve().parents[2]
NET = ROOT / "sim" / "network" / "izmit.net.xml"
OUT = ROOT / "sim" / "output" / "routes"

FLOWS = [
    ("f1", "694260539#0", "171298028#8", 300),
    ("f2", "228663719#0", "206422742#8", 250),
    ("f3", "841054152#1", "228516493#4", 200),
    ("f4", "841054152#1", "228516589#5", 100),
    ("f5", "225566630", "206145892#7", 150),
    ("f6", "225566630", "171298028#8", 150),
]
SCALE = {"s1_normal": 1.0, "s2_yogun": 3.0, "s3_bozulma": 1.0}
DURATION = 900
INCIDENT = {"route": "r_f3", "depart": 120, "lane": "1154015686#4_0", "end_pos": 85, "until": 420}


def build(net, scenario):
    scale = SCALE[scenario]
    lines = ["<routes>"]
    for fid, origin, dest, _ in FLOWS:
        path, _ = net.getShortestPath(net.getEdge(origin), net.getEdge(dest), vClass="passenger")
        edges = " ".join(e.getID() for e in path)
        lines.append(f'    <route id="r_{fid}" edges="{edges}"/>')
    for fid, _, _, vph in FLOWS:
        prob = min(vph * scale / 3600, 1.0)
        lines.append(
            f'    <flow id="{fid}" route="r_{fid}" begin="0" end="{DURATION}" '
            f'probability="{prob:.5f}" departLane="best" departSpeed="max"/>'
        )
    if scenario == "s3_bozulma":
        lines.append(
            f'    <vehicle id="breakdown" route="{INCIDENT["route"]}" depart="{INCIDENT["depart"]}" '
            f'departSpeed="max" color="red">'
        )
        lines.append(
            f'        <stop lane="{INCIDENT["lane"]}" endPos="{INCIDENT["end_pos"]}" until="{INCIDENT["until"]}"/>'
        )
        lines.append("    </vehicle>")
    lines.append("</routes>")
    return "\n".join(lines) + "\n"


def main():
    net = sumolib.net.readNet(str(NET))
    OUT.mkdir(parents=True, exist_ok=True)
    for scenario in SCALE:
        target = OUT / f"{scenario}.rou.xml"
        target.write_text(build(net, scenario), encoding="utf-8")
        print("Yazıldı:", target)


if __name__ == "__main__":
    main()
