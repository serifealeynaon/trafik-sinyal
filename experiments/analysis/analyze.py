import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RUN_DIR = re.compile(r"^(?P<scenario>s\d+_[a-z]+)-(?P<control>fixed|adaptive)-seed(?P<seed>\d+)$")
METRICS = {
    "mean_waiting_s": "Ortalama bekleme (sn)",
    "mean_travel_s": "Ortalama seyahat süresi (sn)",
    "mean_time_loss_s": "Ortalama zaman kaybı (sn)",
    "mean_stops": "Araç başına duruş",
    "mean_speed_kmh": "Ortalama yolculuk hızı (km/sa)",
    "throughput_vph": "Throughput (araç/sa)",
    "mean_halting": "Ortalama duran araç",
    "max_halting": "En yüksek duran araç",
}
LOWER_IS_BETTER = {"mean_waiting_s", "mean_travel_s", "mean_time_loss_s", "mean_stops",
                   "mean_halting", "max_halting"}


def read_tripinfo(path):
    rows = []
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag == "tripinfo":
            rows.append({
                "id": el.get("id"),
                "depart": float(el.get("depart")),
                "arrival": float(el.get("arrival")),
                "duration": float(el.get("duration")),
                "length": float(el.get("routeLength")),
                "waiting": float(el.get("waitingTime")),
                "stops": int(el.get("waitingCount")),
                "time_loss": float(el.get("timeLoss")),
                "stop_time": float(el.get("stopTime", 0)),
            })
            el.clear()
    trips = pd.DataFrame(rows)
    if trips.empty:
        return trips
    return trips[trips["stop_time"] == 0]


def read_summary(path):
    rows = []
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag == "step":
            rows.append({
                "time": float(el.get("time")),
                "running": int(el.get("running")),
                "halting": int(el.get("halting")),
                "arrived": int(el.get("arrived")),
                "mean_speed": float(el.get("meanSpeed")),
            })
            el.clear()
    return pd.DataFrame(rows)


def run_metrics(run_path):
    trips = read_tripinfo(run_path / "tripinfo.xml")
    summary = read_summary(run_path / "summary.xml")
    active = summary[summary["running"] > 0]
    horizon = trips["arrival"].max() if not trips.empty else 0
    return {
        "trips": len(trips),
        "mean_waiting_s": trips["waiting"].mean(),
        "mean_travel_s": trips["duration"].mean(),
        "mean_time_loss_s": trips["time_loss"].mean(),
        "mean_stops": trips["stops"].mean(),
        "mean_speed_kmh": (trips["length"] / trips["duration"]).mean() * 3.6,
        "throughput_vph": len(trips) / horizon * 3600 if horizon else 0.0,
        "mean_halting": active["halting"].mean(),
        "max_halting": int(summary["halting"].max()),
    }


def collect(results_dir):
    rows = []
    for run_path in sorted(p for p in results_dir.iterdir() if p.is_dir()):
        match = RUN_DIR.match(run_path.name)
        if not match or not (run_path / "tripinfo.xml").exists() or not (run_path / "summary.xml").exists():
            continue
        rows.append({
            "run": run_path.name,
            "scenario": match["scenario"],
            "control": match["control"],
            "seed": int(match["seed"]),
            **run_metrics(run_path),
        })
    return pd.DataFrame(rows)


def aggregate(runs):
    grouped = runs.groupby(["scenario", "control"])[list(METRICS)]
    table = grouped.agg(["mean", "std"]).round(2)
    table.columns = [f"{metric}_{stat}" for metric, stat in table.columns]
    table.insert(0, "runs", runs.groupby(["scenario", "control"]).size())
    return table.reset_index()


def improvement(metric, fixed, adaptive):
    if not fixed:
        return float("nan")
    gain = fixed - adaptive if metric in LOWER_IS_BETTER else adaptive - fixed
    return round(gain / fixed * 100, 1) + 0.0


def compare(summary):
    rows = []
    for scenario, group in summary.groupby("scenario"):
        by_control = group.set_index("control")
        if not {"fixed", "adaptive"} <= set(by_control.index):
            continue
        for metric in METRICS:
            fixed = by_control.loc["fixed", f"{metric}_mean"]
            adaptive = by_control.loc["adaptive", f"{metric}_mean"]
            rows.append({
                "scenario": scenario,
                "metric": metric,
                "fixed": fixed,
                "adaptive": adaptive,
                "improvement_pct": improvement(metric, fixed, adaptive),
            })
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    out = args.out or args.results / "analysis"

    if not args.results.is_dir():
        print(f"Sonuç klasörü bulunamadı: {args.results}", file=sys.stderr)
        return 1
    runs = collect(args.results)
    if runs.empty:
        print(f"{args.results} altında geçerli koşu yok", file=sys.stderr)
        return 1

    out.mkdir(parents=True, exist_ok=True)
    summary = aggregate(runs)
    comparison = compare(summary)
    runs.round(3).to_csv(out / "metrics_runs.csv", index=False)
    summary.to_csv(out / "metrics_summary.csv", index=False)
    if not comparison.empty:
        comparison.to_csv(out / "comparison.csv", index=False)

    with pd.option_context("display.width", 160, "display.max_columns", 20):
        print(f"{len(runs)} koşu okundu -> {out}")
        print(summary[["scenario", "control", "runs"] + [f"{m}_mean" for m in METRICS]].to_string(index=False))
        if comparison.empty:
            print("Karşılaştırma için hem fixed hem adaptive koşu gerekli")
        else:
            print(comparison.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
