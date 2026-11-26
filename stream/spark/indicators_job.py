import os

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
)

BOOTSTRAP = os.getenv("KAFKA_INTERNAL_BOOTSTRAP", "kafka:9092")
TOPIC_IN = os.getenv("TOPIC_TRAFFIC_RAW", "traffic.raw")
TOPIC_OUT = os.getenv("TOPIC_TRAFFIC_INDICATORS", "traffic.indicators")
WINDOW_SECONDS = int(os.getenv("WINDOW_SECONDS", "10"))
WATERMARK_SECONDS = int(os.getenv("WATERMARK_SECONDS", "5"))
TRIGGER_SECONDS = int(os.getenv("SPARK_TRIGGER_SECONDS", "2"))
STARTING_OFFSETS = os.getenv("SPARK_STARTING_OFFSETS", "latest")
CHECKPOINT_DIR = os.getenv("SPARK_CHECKPOINT_DIR", "/opt/spark-checkpoints/indicators")

RAW_SCHEMA = StructType([
    StructField("run_id", StringType()),
    StructField("scenario", StringType()),
    StructField("control_mode", StringType()),
    StructField("seed", IntegerType()),
    StructField("sim_time", DoubleType()),
    StructField("event_ts_ms", LongType()),
    StructField("junction_id", StringType()),
    StructField("queue_len", IntegerType()),
    StructField("vehicle_count", IntegerType()),
    StructField("mean_speed", DoubleType()),
    StructField("waiting_time_sum", DoubleType()),
    StructField("occupancy", DoubleType()),
    StructField("current_plan", StringType()),
])


def build_spark():
    return (
        SparkSession.builder
        .appName("traffic-indicators")
        .config("spark.sql.shuffle.partitions", os.getenv("SPARK_SHUFFLE_PARTITIONS", "3"))
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )


def read_raw(spark):
    source = (
        spark.readStream
        .format("kafka")
        .option("kafka.bootstrap.servers", BOOTSTRAP)
        .option("subscribe", TOPIC_IN)
        .option("startingOffsets", STARTING_OFFSETS)
        .option("failOnDataLoss", "false")
        .load()
    )
    parsed = source.select(F.from_json(F.col("value").cast("string"), RAW_SCHEMA).alias("r")).select("r.*")
    return (
        parsed
        .where(F.col("run_id").isNotNull() & F.col("junction_id").isNotNull() & F.col("event_ts_ms").isNotNull())
        .withColumn("event_time", F.timestamp_millis("event_ts_ms"))
    )


def compute_indicators(raw):
    windowed = (
        raw
        .withWatermark("event_time", f"{WATERMARK_SECONDS} seconds")
        .groupBy(
            F.window("event_time", f"{WINDOW_SECONDS} seconds"),
            F.col("run_id"),
            F.col("junction_id"),
        )
        .agg(
            F.avg("queue_len").alias("avg_queue"),
            F.avg("waiting_time_sum").alias("avg_wait"),
            F.avg("mean_speed").alias("avg_speed"),
            F.avg("occupancy").alias("avg_occupancy"),
            F.count(F.lit(1)).alias("record_count"),
            F.min("event_ts_ms").alias("min_event_ts_ms"),
            F.max("event_ts_ms").alias("max_event_ts_ms"),
        )
    )
    return windowed.select(
        "run_id",
        "junction_id",
        F.unix_millis(F.col("window.start")).alias("window_start"),
        F.unix_millis(F.col("window.end")).alias("window_end"),
        F.round("avg_queue", 2).alias("avg_queue"),
        F.round("avg_wait", 2).alias("avg_wait"),
        F.round("avg_speed", 2).alias("avg_speed"),
        F.round("avg_occupancy", 2).alias("avg_occupancy"),
        F.col("record_count").cast("int").alias("record_count"),
        "min_event_ts_ms",
        "max_event_ts_ms",
        F.unix_millis(F.current_timestamp()).alias("spark_out_ts_ms"),
    )


def write_indicators(indicators):
    message = indicators.select(
        F.col("junction_id").alias("key"),
        F.to_json(F.struct(*indicators.columns)).alias("value"),
    )
    return (
        message.writeStream
        .format("kafka")
        .option("kafka.bootstrap.servers", BOOTSTRAP)
        .option("topic", TOPIC_OUT)
        .option("checkpointLocation", CHECKPOINT_DIR)
        .outputMode("append")
        .trigger(processingTime=f"{TRIGGER_SECONDS} seconds")
        .start()
    )


def main():
    spark = build_spark()
    spark.sparkContext.setLogLevel(os.getenv("SPARK_LOG_LEVEL", "WARN"))
    query = write_indicators(compute_indicators(read_raw(spark)))
    print(
        f"Spark işi başladı: {TOPIC_IN} -> {TOPIC_OUT}, pencere={WINDOW_SECONDS} sn, "
        f"watermark={WATERMARK_SECONDS} sn, tetikleme={TRIGGER_SECONDS} sn",
        flush=True,
    )
    query.awaitTermination()


if __name__ == "__main__":
    main()
