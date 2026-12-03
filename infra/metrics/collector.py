import base64
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import docker

PROJECT = os.getenv("COMPOSE_PROJECT_NAME", "trafik-sinyal")
INTERVAL = float(os.getenv("METRICS_INTERVAL_SECONDS", "5"))
CH_URL = f"http://{os.getenv('CLICKHOUSE_HOST', 'clickhouse')}:{os.getenv('CLICKHOUSE_HTTP_PORT_INTERNAL', '8123')}/"
CH_DB = os.getenv("CLICKHOUSE_DB", "traffic")
CH_AUTH = base64.b64encode(
    f"{os.getenv('CLICKHOUSE_USER', 'traffic')}:{os.getenv('CLICKHOUSE_PASSWORD', 'change_me')}".encode()
).decode()


def cpu_percent(stats):
    cpu = stats["cpu_stats"]
    pre = stats["precpu_stats"]
    cpu_delta = cpu["cpu_usage"]["total_usage"] - pre.get("cpu_usage", {}).get("total_usage", 0)
    system_delta = cpu.get("system_cpu_usage", 0) - pre.get("system_cpu_usage", 0)
    cores = cpu.get("online_cpus") or len(cpu["cpu_usage"].get("percpu_usage") or [1])
    if cpu_delta <= 0 or system_delta <= 0:
        return 0.0
    return cpu_delta / system_delta * cores * 100


def memory(stats):
    mem = stats.get("memory_stats", {})
    usage = mem.get("usage", 0)
    cache = mem.get("stats", {}).get("inactive_file", 0)
    limit = mem.get("limit", 0)
    used = max(usage - cache, 0)
    return used, limit, used / limit * 100 if limit else 0.0


def network(stats):
    nets = stats.get("networks") or {}
    return sum(n.get("rx_bytes", 0) for n in nets.values()), sum(n.get("tx_bytes", 0) for n in nets.values())


def measure(container, ts):
    try:
        stats = container.stats(stream=False)
    except docker.errors.APIError:
        return None
    used, limit, mem_pct = memory(stats)
    rx, tx = network(stats)
    return {
        "ts": ts,
        "container": container.name,
        "service": container.labels.get("com.docker.compose.service", container.name),
        "cpu_percent": round(cpu_percent(stats), 3),
        "mem_bytes": used,
        "mem_limit_bytes": limit,
        "mem_percent": round(mem_pct, 3),
        "net_rx_bytes": rx,
        "net_tx_bytes": tx,
    }


def insert(rows):
    body = "\n".join(json.dumps(r) for r in rows).encode()
    query = f"INSERT INTO {CH_DB}.system_metrics FORMAT JSONEachRow"
    req = urllib.request.Request(CH_URL + "?query=" + urllib.parse.quote(query), data=body)
    req.add_header("Authorization", f"Basic {CH_AUTH}")
    urllib.request.urlopen(req, timeout=10).read()


def main():
    client = docker.from_env()
    print(f"Sistem metrikleri toplanıyor: proje={PROJECT}, aralık={INTERVAL} sn", flush=True)
    with ThreadPoolExecutor(max_workers=16) as pool:
        while True:
            started = time.monotonic()
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            containers = client.containers.list(filters={"label": f"com.docker.compose.project={PROJECT}"})
            rows = [r for r in pool.map(lambda c: measure(c, ts), containers) if r]
            if rows:
                try:
                    insert(rows)
                except OSError as err:
                    print(f"ClickHouse'a yazılamadı: {err}", file=sys.stderr, flush=True)
            time.sleep(max(0.0, INTERVAL - (time.monotonic() - started)))


if __name__ == "__main__":
    main()
