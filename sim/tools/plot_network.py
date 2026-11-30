import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import sumolib

ROOT = Path(__file__).resolve().parents[2]
NET = ROOT / "sim" / "network" / "izmit.net.xml"
JUNCTIONS = ROOT / "sim" / "config" / "junctions.json"
OUT = ROOT / "sim" / "network" / "izmit_map.png"
MARGIN = 350


def main():
    net = sumolib.net.readNet(str(NET), withPrograms=True)
    points = {}
    for jid, tls_id in json.loads(JUNCTIONS.read_text(encoding="utf-8")).items():
        conns = net.getTLS(tls_id).getConnections()
        points[jid] = conns[0][0].getEdge().getToNode().getCoord()

    fig, ax = plt.subplots(figsize=(10, 7), dpi=150)
    for edge in net.getEdges():
        xs, ys = zip(*edge.getShape())
        ax.plot(xs, ys, color="#b0b0b0", linewidth=0.6 + 0.4 * edge.getLaneNumber(), solid_capstyle="round")
    for jid, (x, y) in points.items():
        ax.scatter([x], [y], s=130, color="#d62728", zorder=3)
        ax.annotate(jid, (x, y), xytext=(9, 9), textcoords="offset points", fontsize=13, fontweight="bold")

    xs = [p[0] for p in points.values()]
    ys = [p[1] for p in points.values()]
    x0, x1 = min(xs) - MARGIN, max(xs) + MARGIN
    y0, y1 = min(ys) - MARGIN, max(ys) + MARGIN
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.plot([x0 + 40, x0 + 140], [y0 + 40, y0 + 40], color="black", linewidth=3)
    ax.text(x0 + 40, y0 + 65, "100 m", fontsize=10)
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set_title("İzmit, Adnan Menderes koridoru: sinyalize kavşaklar J1, J2, J3")
    fig.savefig(OUT, bbox_inches="tight")
    print("Yazıldı:", OUT)


if __name__ == "__main__":
    main()
