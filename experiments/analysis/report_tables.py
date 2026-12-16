import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from analyze import METRICS, ROOT, RUN_DIR

SCENARIO_NAMES = {"s1_normal": "S1 Normal", "s2_yogun": "S2 Yoğun", "s3_bozulma": "S3 Bozulma"}
LATENCY_NAMES = {
    "e2e": "Uçtan uca",
    "window": "Pencere bekleme",
    "spark_latency": "Spark işleme",
    "decision_latency": "Karar",
    "apply_latency": "SUMO'da uygulama",
    "spark_all_windows": "Spark işleme (tüm pencereler)",
    "kafka_to_clickhouse": "Kafka → ClickHouse",
}


def num(value, digits=1, sign=False):
    if pd.isna(value):
        return "–"
    value = round(value, digits) + 0.0
    text = f"{value:+.{digits}f}" if sign and value else f"{value:.{digits}f}"
    return text.replace(".", ",")


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def traffic_tables(analysis):
    summary = pd.read_csv(analysis / "metrics_summary.csv").set_index(["scenario", "control"])
    comparison = pd.read_csv(analysis / "comparison.csv").set_index(["scenario", "metric"])
    parts = []
    for scenario, name in SCENARIO_NAMES.items():
        if (scenario, "fixed") not in summary.index or (scenario, "adaptive") not in summary.index:
            continue
        rows = []
        for metric, label in METRICS.items():
            cells = [label]
            for control in ("fixed", "adaptive"):
                row = summary.loc[(scenario, control)]
                cells.append(f"{num(row[f'{metric}_mean'], 2)} ± {num(row[f'{metric}_std'], 2)}")
            cells.append(num(comparison.loc[(scenario, metric), "improvement_pct"], 1, sign=True))
            rows.append(cells)
        parts.append(f"**{name}**\n\n" + table(["Metrik", "Sabit zamanlı", "Adaptif", "İyileşme (%)"], rows))
    return "\n\n".join(parts)


def overview_table(analysis):
    comparison = pd.read_csv(analysis / "comparison.csv")
    pivot = comparison.pivot(index="metric", columns="scenario", values="improvement_pct")
    scenarios = [s for s in SCENARIO_NAMES if s in pivot.columns]
    rows = [[label] + [num(pivot.loc[metric, s], 1, sign=True) for s in scenarios]
            for metric, label in METRICS.items() if metric in pivot.index]
    return table(["Metrik"] + [SCENARIO_NAMES[s] for s in scenarios], rows)


def command_table(results):
    counts = {}
    for path in sorted(results.glob("*-adaptive-*/run.json")):
        match = RUN_DIR.match(path.parent.name)
        if match:
            info = json.loads(path.read_text(encoding="utf-8"))
            counts.setdefault(match["scenario"], []).append(info.get("applied_commands", 0))
    rows = [[SCENARIO_NAMES[s], ", ".join(str(c) for c in counts[s]), num(sum(counts[s]) / len(counts[s]), 1)]
            for s in SCENARIO_NAMES if s in counts]
    return table(["Senaryo", "Seed 1, 2, 3", "Ortalama"], rows) if rows else ""


def latency_table(analysis):
    path = analysis / "latency_summary.csv"
    if not path.exists():
        return ""
    data = pd.read_csv(path)
    rows = [[LATENCY_NAMES.get(r.measure, r.measure), r.count, num(r.mean_ms / 1000, 2), num(r.p50_ms / 1000, 2),
             num(r.p95_ms / 1000, 2), num(r.max_ms / 1000, 2)] for r in data.itertuples()]
    return table(["Ölçüm", "Adet", "Ortalama (sn)", "Medyan (sn)", "p95 (sn)", "En yüksek (sn)"], rows)


def stream_table(analysis):
    path = analysis / "stream_summary.csv"
    if not path.exists():
        return ""
    data = pd.read_csv(path)
    data["scenario"] = data["run_id"].str.split("-").str[0]
    rows = []
    for scenario, group in data.groupby("scenario", sort=False):
        rows.append([
            SCENARIO_NAMES.get(scenario, scenario), len(group), int(group["records"].sum()),
            num(group["records_per_s"].mean(), 2), int(group["missing_records"].sum()),
            int(group["duplicate_records"].sum()), num(group["max_gap_ms"].max() / 1000, 2),
            f"{int(group['windows_written'].sum())} / {int(group['windows_expected'].sum())}",
            int(group["late_records"].sum()),
        ])
    return table(["Senaryo", "Koşu", "Kayıt", "Kayıt/sn", "Eksik", "Tekrar", "En uzun boşluk (sn)",
                  "Yazılan / beklenen pencere", "Geç kayıt"], rows)


def resource_table(analysis):
    path = analysis / "resources_summary.csv"
    if not path.exists():
        return ""
    data = pd.read_csv(path)
    rows = [[r.service, num(r.cpu_mean), num(r.cpu_max), num(r.mem_mean_mib, 0), num(r.mem_max_mib, 0)]
            for r in data.itertuples()]
    return table(["Servis", "CPU ort. (%)", "CPU en yüksek (%)", "Bellek ort. (MiB)", "Bellek en yüksek (MiB)"], rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    analysis = args.results / "analysis"
    if not (analysis / "comparison.csv").exists():
        print(f"{analysis / 'comparison.csv'} yok, önce analyze.py çalıştırılmalı", file=sys.stderr)
        return 1

    sections = [
        ("İyileşme özeti", overview_table(analysis)),
        ("Trafik metrikleri", traffic_tables(analysis)),
        ("Uygulanan komut sayısı", command_table(args.results)),
        ("Gecikme", latency_table(analysis)),
        ("Akış hızı ve sürekliliği", stream_table(analysis)),
        ("Kaynak kullanımı", resource_table(analysis)),
    ]
    text = "\n\n".join(f"## {title}\n\n{body}" for title, body in sections if body) + "\n"
    out = args.out or analysis / "tables.md"
    out.write_text(text, encoding="utf-8")
    print(f"Tablolar -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
