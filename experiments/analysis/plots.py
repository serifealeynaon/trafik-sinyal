import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from analyze import METRICS, ROOT, RUN_DIR, read_summary

SCENARIO_NAMES = {"s1_normal": "S1 Normal", "s2_yogun": "S2 Yoğun", "s3_bozulma": "S3 Bozulma"}
CONTROL_NAMES = {"fixed": "Sabit zamanlı", "adaptive": "Adaptif"}
CONTROL_COLORS = {"fixed": "#8c8c8c", "adaptive": "#1f77b4"}


def bar_chart(summary, metric, out):
    scenarios = [s for s in SCENARIO_NAMES if s in set(summary["scenario"])]
    controls = [c for c in CONTROL_NAMES if c in set(summary["control"])]
    width = 0.8 / len(controls)
    fig, ax = plt.subplots(figsize=(7, 4))
    for i, control in enumerate(controls):
        part = summary[summary["control"] == control].set_index("scenario").reindex(scenarios)
        xs = [x + (i - (len(controls) - 1) / 2) * width for x in range(len(scenarios))]
        ax.bar(xs, part[f"{metric}_mean"], width, yerr=part[f"{metric}_std"].fillna(0), capsize=4,
               label=CONTROL_NAMES[control], color=CONTROL_COLORS[control])
    ax.set_xticks(range(len(scenarios)))
    ax.set_xticklabels([SCENARIO_NAMES[s] for s in scenarios])
    ax.set_ylabel(METRICS[metric])
    ax.set_title(METRICS[metric])
    ax.grid(axis="y", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / f"{metric}.png", dpi=150)
    plt.close(fig)


def halting_chart(results_dir, out, window=30):
    series = {}
    last_active = 0.0
    for run_path in sorted(p for p in results_dir.iterdir() if p.is_dir()):
        match = RUN_DIR.match(run_path.name)
        if not match or not (run_path / "summary.xml").exists():
            continue
        summary = read_summary(run_path / "summary.xml")
        active = summary.loc[summary["running"] > 0, "time"]
        if not active.empty:
            last_active = max(last_active, active.max())
        series.setdefault((match["scenario"], match["control"]), []).append(summary.set_index("time")["halting"])
    scenarios = [s for s in SCENARIO_NAMES if any(k[0] == s for k in series)]
    if not scenarios:
        return
    fig, axes = plt.subplots(len(scenarios), 1, figsize=(8, 2.8 * len(scenarios)), squeeze=False)
    for ax, scenario in zip(axes[:, 0], scenarios):
        for control in CONTROL_NAMES:
            runs = series.get((scenario, control))
            if not runs:
                continue
            mean = pd.concat(runs, axis=1).mean(axis=1).rolling(window, min_periods=1).mean()
            ax.plot(mean.index, mean.values, label=CONTROL_NAMES[control], color=CONTROL_COLORS[control])
        ax.set_xlim(0, last_active + 30)
        ax.set_title(SCENARIO_NAMES[scenario])
        ax.set_ylabel("Duran araç")
        ax.grid(alpha=0.3)
        ax.legend(loc="upper right")
    axes[-1, 0].set_xlabel("Simülasyon zamanı (sn)")
    fig.tight_layout()
    fig.savefig(out / "halting_timeseries.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    out = args.out or args.results / "analysis"
    summary_csv = out / "metrics_summary.csv"
    if not summary_csv.exists():
        print(f"{summary_csv} yok, önce analyze.py çalıştırılmalı", file=sys.stderr)
        return 1

    summary = pd.read_csv(summary_csv)
    figures = out / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    for metric in METRICS:
        bar_chart(summary, metric, figures)
    halting_chart(args.results, figures)
    print(f"Grafikler -> {figures}")
    for path in sorted(figures.glob("*.png")):
        print(" ", path.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
