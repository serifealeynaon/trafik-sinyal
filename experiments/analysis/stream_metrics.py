import argparse
import os
import sys
import urllib.error
from pathlib import Path

import pandas as pd

from latency import CH_URL, ROOT, query, run_condition

WINDOW_MS = int(os.getenv("WINDOW_SECONDS", "10")) * 1000
WATERMARK_MS = int(os.getenv("WATERMARK_SECONDS", "5")) * 1000


def raw_table(cond):
    return query(
        "SELECT run_id, sum(n) AS records, sum(steps) AS received, max(last_step) * count() AS expected, "
        "max(gap) AS max_gap_ms, (max(last_ts) - min(first_ts)) / 1000 AS duration_s "
        "FROM (SELECT run_id, junction_id, count() AS n, uniqExact(sim_time) AS steps, max(sim_time) AS last_step, "
        "min(event_ts_ms) AS first_ts, max(event_ts_ms) AS last_ts, "
        "arrayMax(arrayDifference(arraySort(groupArray(event_ts_ms)))) AS gap "
        f"FROM traffic_raw WHERE {cond} GROUP BY run_id, junction_id) GROUP BY run_id ORDER BY run_id"
    )


def window_table(cond):
    return query(
        "SELECT w.run_id AS run_id, count() AS windows_expected, countIf(i.record_count > 0) AS windows_written, "
        "sum(w.n) AS window_records, sum(i.record_count) AS processed_records "
        f"FROM (SELECT run_id, junction_id, intDiv(event_ts_ms, {WINDOW_MS}) * {WINDOW_MS} AS window_start, count() AS n "
        f"FROM traffic_raw WHERE {cond} GROUP BY run_id, junction_id, window_start) AS w "
        "INNER JOIN (SELECT run_id, max(event_ts_ms) AS end_ms FROM traffic_raw "
        f"WHERE {cond} GROUP BY run_id) AS r ON w.run_id = r.run_id "
        "LEFT JOIN (SELECT run_id, junction_id, window_start, record_count FROM traffic_indicators FINAL "
        f"WHERE {cond}) AS i "
        "ON w.run_id = i.run_id AND w.junction_id = i.junction_id AND w.window_start = i.window_start "
        f"WHERE w.window_start + {WINDOW_MS + WATERMARK_MS} <= r.end_ms GROUP BY run_id ORDER BY run_id"
    )


def stream_table(cond):
    raw = raw_table(cond)
    if raw.empty:
        return raw
    table = raw.merge(window_table(cond), on="run_id", how="left")
    return pd.DataFrame({
        "run_id": table["run_id"],
        "duration_s": table["duration_s"].round(1),
        "records": table["records"],
        "records_per_s": (table["records"] / table["duration_s"]).round(2),
        "missing_records": (table["expected"] - table["received"]).astype(int),
        "duplicate_records": table["records"] - table["received"],
        "max_gap_ms": table["max_gap_ms"],
        "windows_expected": table["windows_expected"],
        "windows_written": table["windows_written"],
        "late_records": table["window_records"] - table["processed_records"],
        "continuity_pct": (table["received"] / table["expected"] * 100).round(2),
        "window_continuity_pct": (table["windows_written"] / table["windows_expected"] * 100).round(2),
    })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", help="run_id için LIKE deseni, verilmezse results altındaki run.json dosyaları kullanılır")
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "analysis")
    args = parser.parse_args()

    try:
        cond, label = run_condition(args.runs, args.results)
        table = stream_table(cond)
    except (urllib.error.URLError, OSError) as err:
        print(f"ClickHouse'a bağlanılamadı ({CH_URL}): {err}", file=sys.stderr)
        return 1
    if table.empty:
        print(f"{label} için kayıt yok", file=sys.stderr)
        return 1

    args.out.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.out / "stream_summary.csv", index=False)
    with pd.option_context("display.width", 220, "display.max_columns", 20):
        print(f"Koşular: {label} -> {args.out}")
        print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
