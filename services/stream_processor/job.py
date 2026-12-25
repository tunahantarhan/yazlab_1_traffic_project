import os
import time
from pathlib import Path

import yaml
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, IntegerType, LongType, StringType, StructField, StructType

# sadece pencere bazlı göstergeler hesaplanır, kontrol kararı burada verilmez

RAW_SCHEMA = StructType([
    StructField("run_id", StringType()),
    StructField("scenario", StringType()),
    StructField("mode", StringType()),
    StructField("seed", IntegerType()),
    StructField("sim_time", DoubleType()),
    StructField("event_time", LongType()),
    StructField("produced_at", LongType()),
    StructField("intersection", StringType()),
    StructField("tls_id", StringType()),
    StructField("program_id", StringType()),
    StructField("direction", StringType()),
    StructField("lane_id", StringType()),
    StructField("vehicle_count", IntegerType()),
    StructField("queue_length", IntegerType()),
    StructField("waiting_time", DoubleType()),
    StructField("mean_speed", DoubleType()),
    StructField("occupancy", DoubleType()),
])


def load_settings():
    path = Path(os.environ.get("SETTINGS_PATH", "/app/config/settings.yaml"))
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def direction_sum(column, direction):
    return F.sum(F.when(F.col("direction") == direction, F.col(column)).otherwise(0))


def build_indicators(raw, window_size, slide, watermark, sample_interval):
    records = (
        raw.select(F.from_json(F.col("value").cast("string"), RAW_SCHEMA).alias("r"))
        .select("r.*")
        .where(F.col("run_id").isNotNull())
        .withColumn("event_ts", F.timestamp_millis("event_time"))
    )

    grouped = (
        records.withWatermark("event_ts", f"{watermark} seconds")
        .groupBy(
            F.window("event_ts", f"{window_size} seconds", f"{slide} seconds"),
            "run_id", "scenario", "mode", "seed", "intersection", "tls_id",
        )
        .agg(
            F.count("*").alias("record_count"),
            direction_sum("queue_length", "main").alias("main_queue_sum"),
            direction_sum("queue_length", "side").alias("side_queue_sum"),
            direction_sum("waiting_time", "main").alias("main_wait_sum"),
            direction_sum("waiting_time", "side").alias("side_wait_sum"),
            direction_sum("vehicle_count", "main").alias("main_vehicle_sum"),
            direction_sum("vehicle_count", "side").alias("side_vehicle_sum"),
            F.max("queue_length").alias("max_lane_queue"),
            F.avg(F.when(F.col("vehicle_count") > 0, F.col("mean_speed"))).alias("avg_speed"),
            F.avg("occupancy").alias("avg_occupancy"),
            F.max_by("program_id", "sim_time").alias("program_id"),
            F.min("sim_time").alias("sim_time_start"),
            F.max("sim_time").alias("sim_time_end"),
            # gecikme ölçümü için pencerenin en yeni ham kaydının üretim zamanı taşınır
            F.max("produced_at").alias("source_produced_at"),
        )
    )

    # penceredeki örnek sayısı, şerit toplamlarını adım başına çevirmek için kullanılır
    steps = F.round((F.col("sim_time_end") - F.col("sim_time_start")) / sample_interval).cast("int") + 1
    # bekleme süresi araç başına ortalamaya çevrilir, araç yoksa 0 kabul edilir
    def per_vehicle(wait_col, vehicle_col):
        return F.when(F.col(vehicle_col) > 0, F.col(wait_col) / F.col(vehicle_col)).otherwise(0.0)

    return grouped.select(
        "run_id", "scenario", "mode", "seed", "intersection", "tls_id", "program_id",
        F.unix_millis(F.col("window.start")).alias("window_start"),
        F.unix_millis(F.col("window.end")).alias("window_end"),
        "sim_time_start", "sim_time_end", steps.alias("steps"), "record_count",
        F.round(F.col("main_queue_sum") / steps, 2).alias("main_queue"),
        F.round(F.col("side_queue_sum") / steps, 2).alias("side_queue"),
        F.round(per_vehicle("main_wait_sum", "main_vehicle_sum"), 2).alias("main_wait"),
        F.round(per_vehicle("side_wait_sum", "side_vehicle_sum"), 2).alias("side_wait"),
        "max_lane_queue",
        F.round(F.coalesce(F.col("avg_speed"), F.lit(0.0)), 2).alias("avg_speed"),
        F.round(F.col("avg_occupancy"), 4).alias("avg_occupancy"),
        "source_produced_at",
        F.unix_millis(F.current_timestamp()).alias("emitted_at"),
    )


def main():
    # compose healthcheck'i bu dosyaya bakar, eski çalışmadan kalan işaret silinir
    ready_file = Path(os.environ.get("READY_FILE", "/tmp/stream_ready"))
    ready_file.unlink(missing_ok=True)
    settings = load_settings()
    stream = settings["stream"]
    sim = settings["simulation"]
    sample_interval = sim["step_length"] * sim.get("publish_interval", 1)
    bootstrap = os.environ["KAFKA_BOOTSTRAP"]

    spark = SparkSession.builder.appName("traffic-indicators").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    # tek makinede küçük veri olduğu için shuffle partition sayısı düşürülür
    spark.conf.set("spark.sql.shuffle.partitions", "4")

    raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", bootstrap)
        .option("subscribe", os.environ["KAFKA_TOPIC_RAW"])
        .option("startingOffsets", "latest")
        .option("failOnDataLoss", "false")
        .load()
    )

    indicators = build_indicators(raw, stream["window_size"], stream["slide"], stream["watermark"], sample_interval)

    query = (
        indicators.select(
            F.col("tls_id").alias("key"),
            F.to_json(F.struct("*")).alias("value"),
        )
        .writeStream.format("kafka")
        .option("kafka.bootstrap.servers", bootstrap)
        .option("topic", os.environ["KAFKA_TOPIC_INDICATORS"])
        .option("checkpointLocation", os.environ.get("CHECKPOINT_DIR", "/tmp/checkpoints/indicators"))
        # pencere watermark'ı geçince bir kez yazılır
        .outputMode("append")
        .trigger(processingTime=f"{stream.get('trigger_seconds', 2)} seconds")
        .start()
    )
    # latest offset'ler ilk trigger'da belirlenir, deney scripti bridge'i bu satırdan sonra başlatır
    while query.isActive and query.lastProgress is None:
        time.sleep(1)
    ready_file.touch()
    print("indicators akışı hazır", flush=True)
    query.awaitTermination()


if __name__ == "__main__":
    main()
