import argparse
import base64
import io
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

CH_URL = f"http://localhost:{os.getenv('CLICKHOUSE_HTTP_PORT', '8123')}/"
CH_DB = os.getenv("CLICKHOUSE_DB", "traffic")
CH_AUTH = base64.b64encode(
    f"{os.getenv('CLICKHOUSE_USER', 'traffic')}:{os.getenv('CLICKHOUSE_PASSWORD', 'change_me')}".encode()
).decode()

STEPS = {
    "window_ms": "Pencere bekleme",
    "spark_latency_ms": "Spark işleme",
    "decision_latency_ms": "Karar",
    "apply_latency_ms": "SUMO'da uygulama",
}
STEP_COLORS = ["#c7c7c7", "#ff7f0e", "#2ca02c", "#1f77b4"]
LATE_MARGIN_MS = 30000
SCENARIO_NAMES = {"s1_normal": "S1 Normal", "s2_yogun": "S2 Yoğun", "s3_bozulma": "S3 Bozulma"}


def query(sql):
    url = CH_URL + "?" + urllib.parse.urlencode({"database": CH_DB, "default_format": "CSVWithNames"})
    req = urllib.request.Request(url, data=sql.encode())
    req.add_header("Authorization", f"Basic {CH_AUTH}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return pd.read_csv(io.StringIO(resp.read().decode()))


def describe(series, name):
    return {
        "measure": name,
        "count": int(series.count()),
        "mean_ms": round(series.mean(), 1),
        "p50_ms": round(series.quantile(0.5), 1),
        "p95_ms": round(series.quantile(0.95), 1),
        "max_ms": round(series.max(), 1),
    }


def run_condition(pattern, results):
    if pattern:
        return f"run_id LIKE '{pattern}'", pattern
    ids = sorted(json.loads(p.read_text(encoding="utf-8"))["run_id"]
                 for p in results.glob("*-adaptive-*/run.json"))
    if not ids:
        return "run_id LIKE '%-adaptive-%'", "%-adaptive-%"
    return "run_id IN (" + ", ".join(f"'{i}'" for i in ids) + ")", f"{len(ids)} koşu ({results})"


def latency_tables(cond):
    commands = query(
        "SELECT run_id, junction_id, command_id, plan_id, sim_time, e2e_latency_ms, spark_latency_ms, "
        f"decision_latency_ms, apply_latency_ms FROM v_latency WHERE {cond} ORDER BY applied_time"
    )
    windows = query(
        "SELECT i.spark_out_ts_ms - i.max_event_ts_ms AS spark_window_ms FROM traffic_indicators AS i FINAL "
        f"INNER JOIN (SELECT run_id, max(event_ts_ms) AS run_end_ms FROM traffic_raw WHERE {cond} GROUP BY run_id) AS r "
        f"ON i.run_id = r.run_id WHERE i.spark_out_ts_ms <= r.run_end_ms + {LATE_MARGIN_MS}"
    )
    ingest = query(
        "SELECT toUnixTimestamp64Milli(ingest_time) - event_ts_ms AS ingest_ms FROM traffic_raw "
        f"WHERE {cond}"
    )
    if not commands.empty:
        commands["scenario"] = commands["run_id"].str.split("-").str[0]
        commands["window_ms"] = (commands["e2e_latency_ms"] - commands["spark_latency_ms"]
                                 - commands["decision_latency_ms"] - commands["apply_latency_ms"])
    rows = []
    if not commands.empty:
        rows.append(describe(commands["e2e_latency_ms"], "e2e"))
        rows += [describe(commands[col], col.removesuffix("_ms")) for col in STEPS]
    if not windows.empty:
        rows.append(describe(windows["spark_window_ms"], "spark_all_windows"))
    if not ingest.empty:
        rows.append(describe(ingest["ingest_ms"], "kafka_to_clickhouse"))
    return commands, pd.DataFrame(rows)


def resource_table(cond):
    bounds = query(
        "SELECT min(event_time) AS start, max(event_time) AS end FROM traffic_raw "
        f"WHERE {cond}"
    )
    if bounds.empty or pd.isna(bounds.loc[0, "start"]):
        return pd.DataFrame()
    start, end = bounds.loc[0, "start"], bounds.loc[0, "end"]
    return query(
        "SELECT service, count() AS samples, round(avg(cpu_percent), 1) AS cpu_mean, "
        "round(max(cpu_percent), 1) AS cpu_max, round(avg(mem_bytes) / 1048576, 1) AS mem_mean_mib, "
        "round(max(mem_bytes) / 1048576, 1) AS mem_max_mib FROM system_metrics "
        f"WHERE ts BETWEEN '{start}' AND '{end}' GROUP BY service ORDER BY cpu_mean DESC"
    )


def breakdown_chart(commands, out):
    by_scenario = commands.groupby("scenario")[list(STEPS)].mean() / 1000
    by_scenario.index = [SCENARIO_NAMES.get(s, s) for s in by_scenario.index]
    fig, ax = plt.subplots(figsize=(7, 2.2 + 0.6 * len(by_scenario)))
    left = pd.Series(0.0, index=by_scenario.index)
    for (col, label), color in zip(STEPS.items(), STEP_COLORS):
        ax.barh(by_scenario.index, by_scenario[col], left=left, color=color, label=label)
        left += by_scenario[col]
    for y, total in enumerate(left):
        ax.text(total + 0.2, y, f"{total:.1f} sn", va="center")
    ax.set_xlabel("Ortalama gecikme (sn)")
    ax.set_title("Uçtan uca gecikmenin adımlara dağılımı")
    ax.set_xlim(0, left.max() * 1.18)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.5), ncol=4, fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(out / "latency_breakdown.png", dpi=150)
    plt.close(fig)


def distribution_chart(commands, out):
    fig, ax = plt.subplots(figsize=(7, 3.5))
    data = [commands["e2e_latency_ms"] / 1000] + [commands[c] / 1000 for c in list(STEPS)[1:]]
    ax.boxplot(data, tick_labels=["Uçtan uca"] + list(STEPS.values())[1:], showmeans=True)
    ax.set_ylabel("Gecikme (sn)")
    ax.set_title(f"Gecikme dağılımı ({len(commands)} komut)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "latency_distribution.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", help="run_id için LIKE deseni, verilmezse results altındaki run.json dosyaları kullanılır")
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "analysis")
    args = parser.parse_args()

    try:
        cond, label = run_condition(args.runs, args.results)
        commands, summary = latency_tables(cond)
        resources = resource_table(cond)
    except (urllib.error.URLError, OSError) as err:
        print(f"ClickHouse'a bağlanılamadı ({CH_URL}): {err}", file=sys.stderr)
        return 1
    if summary.empty:
        print(f"{label} için kayıt yok", file=sys.stderr)
        return 1

    figures = args.out / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    summary.to_csv(args.out / "latency_summary.csv", index=False)
    if not commands.empty:
        commands.to_csv(args.out / "latency_commands.csv", index=False)
        breakdown_chart(commands, figures)
        distribution_chart(commands, figures)
    if not resources.empty:
        resources.to_csv(args.out / "resources_summary.csv", index=False)

    with pd.option_context("display.width", 160, "display.max_columns", 20):
        print(f"Koşular: {label} -> {args.out}")
        print(summary.to_string(index=False))
        if not resources.empty:
            print(resources.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
