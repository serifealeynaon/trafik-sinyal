#!/bin/bash

CH_DB="${CLICKHOUSE_DB:-traffic}"
CH_BROKER="${KAFKA_INTERNAL_BOOTSTRAP:-kafka:9092}"
CH_TOPIC_COMMANDS="${TOPIC_SIGNAL_COMMANDS:-signal.commands}"
CH_TOPIC_APPLIED="${TOPIC_SIGNAL_APPLIED:-signal.applied}"

clickhouse client --user "${CLICKHOUSE_USER:-default}" --password "${CLICKHOUSE_PASSWORD:-}" --multiquery <<SQL
CREATE TABLE IF NOT EXISTS ${CH_DB}.signal_commands
(
    command_id String,
    run_id String,
    junction_id LowCardinality(String),
    plan_id LowCardinality(String),
    level LowCardinality(String),
    reason String,
    source_window_end Int64,
    source_event_ts_ms Int64,
    decision_ts_ms Int64,
    decision_time DateTime64(3, 'UTC'),
    ingest_time DateTime64(3, 'UTC')
)
ENGINE = ReplacingMergeTree(ingest_time)
PARTITION BY toYYYYMMDD(decision_time)
ORDER BY (run_id, command_id);

CREATE TABLE IF NOT EXISTS ${CH_DB}.kafka_signal_commands
(
    command_id String,
    run_id String,
    junction_id String,
    plan_id String,
    level String,
    reason String,
    source_window_end Int64,
    source_event_ts_ms Int64,
    decision_ts_ms Int64
)
ENGINE = Kafka
SETTINGS
    kafka_broker_list = '${CH_BROKER}',
    kafka_topic_list = '${CH_TOPIC_COMMANDS}',
    kafka_group_name = 'clickhouse_signal_commands',
    kafka_format = 'JSONEachRow',
    kafka_num_consumers = 1,
    kafka_flush_interval_ms = 1000,
    kafka_skip_broken_messages = 1000;

CREATE MATERIALIZED VIEW IF NOT EXISTS ${CH_DB}.mv_signal_commands TO ${CH_DB}.signal_commands AS
SELECT
    command_id,
    run_id,
    junction_id,
    plan_id,
    level,
    reason,
    source_window_end,
    source_event_ts_ms,
    decision_ts_ms,
    fromUnixTimestamp64Milli(decision_ts_ms, 'UTC') AS decision_time,
    now64(3, 'UTC') AS ingest_time
FROM ${CH_DB}.kafka_signal_commands;

CREATE TABLE IF NOT EXISTS ${CH_DB}.signal_applied
(
    command_id String,
    run_id String,
    junction_id LowCardinality(String),
    plan_id LowCardinality(String),
    source_event_ts_ms Int64,
    sim_time Float64,
    applied_ts_ms Int64,
    applied_time DateTime64(3, 'UTC'),
    ingest_time DateTime64(3, 'UTC')
)
ENGINE = ReplacingMergeTree(ingest_time)
PARTITION BY toYYYYMMDD(applied_time)
ORDER BY (run_id, command_id);

CREATE TABLE IF NOT EXISTS ${CH_DB}.kafka_signal_applied
(
    command_id String,
    run_id String,
    junction_id String,
    plan_id String,
    source_event_ts_ms Int64,
    sim_time Float64,
    applied_ts_ms Int64
)
ENGINE = Kafka
SETTINGS
    kafka_broker_list = '${CH_BROKER}',
    kafka_topic_list = '${CH_TOPIC_APPLIED}',
    kafka_group_name = 'clickhouse_signal_applied',
    kafka_format = 'JSONEachRow',
    kafka_num_consumers = 1,
    kafka_flush_interval_ms = 1000,
    kafka_skip_broken_messages = 1000;

CREATE MATERIALIZED VIEW IF NOT EXISTS ${CH_DB}.mv_signal_applied TO ${CH_DB}.signal_applied AS
SELECT
    command_id,
    run_id,
    junction_id,
    plan_id,
    source_event_ts_ms,
    sim_time,
    applied_ts_ms,
    fromUnixTimestamp64Milli(applied_ts_ms, 'UTC') AS applied_time,
    now64(3, 'UTC') AS ingest_time
FROM ${CH_DB}.kafka_signal_applied;

CREATE VIEW IF NOT EXISTS ${CH_DB}.v_latency AS
SELECT
    a.run_id AS run_id,
    a.junction_id AS junction_id,
    a.command_id AS command_id,
    a.plan_id AS plan_id,
    a.sim_time AS sim_time,
    a.applied_time AS applied_time,
    a.applied_ts_ms - a.source_event_ts_ms AS e2e_latency_ms,
    i.spark_out_ts_ms - i.max_event_ts_ms AS spark_latency_ms,
    c.decision_ts_ms - i.spark_out_ts_ms AS decision_latency_ms,
    a.applied_ts_ms - c.decision_ts_ms AS apply_latency_ms
FROM ${CH_DB}.signal_applied AS a FINAL
LEFT JOIN ${CH_DB}.signal_commands AS c FINAL
    ON a.run_id = c.run_id AND a.command_id = c.command_id
LEFT JOIN ${CH_DB}.traffic_indicators AS i FINAL
    ON c.run_id = i.run_id AND c.junction_id = i.junction_id AND c.source_window_end = i.window_end;
SQL
