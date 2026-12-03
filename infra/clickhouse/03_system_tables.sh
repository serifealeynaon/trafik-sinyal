#!/bin/bash

CH_DB="${CLICKHOUSE_DB:-traffic}"

clickhouse client --user "${CLICKHOUSE_USER:-default}" --password "${CLICKHOUSE_PASSWORD:-}" --multiquery <<SQL
CREATE TABLE IF NOT EXISTS ${CH_DB}.system_metrics
(
    ts DateTime64(3, 'UTC'),
    container LowCardinality(String),
    service LowCardinality(String),
    cpu_percent Float64,
    mem_bytes UInt64,
    mem_limit_bytes UInt64,
    mem_percent Float64,
    net_rx_bytes UInt64,
    net_tx_bytes UInt64
)
ENGINE = MergeTree
PARTITION BY toYYYYMMDD(ts)
ORDER BY (service, ts)
TTL toDateTime(ts) + INTERVAL 14 DAY;
SQL
