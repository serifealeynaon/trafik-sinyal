#!/bin/bash

CH_DB="${CLICKHOUSE_DB:-traffic}"
CH_BROKER="${KAFKA_INTERNAL_BOOTSTRAP:-kafka:9092}"
CH_TOPIC_RAW="${TOPIC_TRAFFIC_RAW:-traffic.raw}"
CH_TOPIC_INDICATORS="${TOPIC_TRAFFIC_INDICATORS:-traffic.indicators}"

clickhouse client --user "${CLICKHOUSE_USER:-default}" --password "${CLICKHOUSE_PASSWORD:-}" --multiquery <<SQL
CREATE TABLE IF NOT EXISTS ${CH_DB}.traffic_raw
(
    run_id String,
    scenario LowCardinality(String),
    control_mode LowCardinality(String),
    seed UInt32,
    sim_time Float64,
    event_ts_ms Int64,
    event_time DateTime64(3, 'UTC'),
    junction_id LowCardinality(String),
    queue_len UInt32,
    vehicle_count UInt32,
    mean_speed Float64,
    waiting_time_sum Float64,
    occupancy Float64,
    current_plan LowCardinality(String),
    ingest_time DateTime64(3, 'UTC')
)
ENGINE = MergeTree
PARTITION BY toYYYYMMDD(event_time)
ORDER BY (run_id, junction_id, event_ts_ms);

CREATE TABLE IF NOT EXISTS ${CH_DB}.kafka_traffic_raw
(
    run_id String,
    scenario String,
    control_mode String,
    seed UInt32,
    sim_time Float64,
    event_ts_ms Int64,
    junction_id String,
    queue_len UInt32,
    vehicle_count UInt32,
    mean_speed Float64,
    waiting_time_sum Float64,
    occupancy Float64,
    current_plan String
)
ENGINE = Kafka
SETTINGS
    kafka_broker_list = '${CH_BROKER}',
    kafka_topic_list = '${CH_TOPIC_RAW}',
    kafka_group_name = 'clickhouse_traffic_raw',
    kafka_format = 'JSONEachRow',
    kafka_num_consumers = 1,
    kafka_flush_interval_ms = 1000,
    kafka_skip_broken_messages = 1000;

CREATE MATERIALIZED VIEW IF NOT EXISTS ${CH_DB}.mv_traffic_raw TO ${CH_DB}.traffic_raw AS
SELECT
    run_id,
    scenario,
    control_mode,
    seed,
    sim_time,
    event_ts_ms,
    fromUnixTimestamp64Milli(event_ts_ms, 'UTC') AS event_time,
    junction_id,
    queue_len,
    vehicle_count,
    mean_speed,
    waiting_time_sum,
    occupancy,
    current_plan,
    now64(3, 'UTC') AS ingest_time
FROM ${CH_DB}.kafka_traffic_raw;

CREATE TABLE IF NOT EXISTS ${CH_DB}.traffic_indicators
(
    run_id String,
    junction_id LowCardinality(String),
    window_start Int64,
    window_end Int64,
    window_start_time DateTime64(3, 'UTC'),
    avg_queue Float64,
    avg_wait Float64,
    avg_speed Float64,
    avg_occupancy Float64,
    record_count UInt32,
    min_event_ts_ms Int64,
    max_event_ts_ms Int64,
    spark_out_ts_ms Int64,
    ingest_time DateTime64(3, 'UTC')
)
ENGINE = ReplacingMergeTree(ingest_time)
PARTITION BY toYYYYMMDD(window_start_time)
ORDER BY (run_id, junction_id, window_start);

CREATE TABLE IF NOT EXISTS ${CH_DB}.kafka_traffic_indicators
(
    run_id String,
    junction_id String,
    window_start Int64,
    window_end Int64,
    avg_queue Float64,
    avg_wait Float64,
    avg_speed Float64,
    avg_occupancy Float64,
    record_count UInt32,
    min_event_ts_ms Int64,
    max_event_ts_ms Int64,
    spark_out_ts_ms Int64
)
ENGINE = Kafka
SETTINGS
    kafka_broker_list = '${CH_BROKER}',
    kafka_topic_list = '${CH_TOPIC_INDICATORS}',
    kafka_group_name = 'clickhouse_traffic_indicators',
    kafka_format = 'JSONEachRow',
    kafka_num_consumers = 1,
    kafka_flush_interval_ms = 1000,
    kafka_skip_broken_messages = 1000;

CREATE MATERIALIZED VIEW IF NOT EXISTS ${CH_DB}.mv_traffic_indicators TO ${CH_DB}.traffic_indicators AS
SELECT
    run_id,
    junction_id,
    window_start,
    window_end,
    fromUnixTimestamp64Milli(window_start, 'UTC') AS window_start_time,
    avg_queue,
    avg_wait,
    avg_speed,
    avg_occupancy,
    record_count,
    min_event_ts_ms,
    max_event_ts_ms,
    spark_out_ts_ms,
    now64(3, 'UTC') AS ingest_time
FROM ${CH_DB}.kafka_traffic_indicators;
SQL
