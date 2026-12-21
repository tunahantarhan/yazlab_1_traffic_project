-- her topic için: kafka engine tablosu -> materialized view -> MergeTree tablosu
-- zaman alanları kafka'da epoch ms olarak gelir, MV içinde DateTime64'e çevrilir
-- broker ve topic adları config/kafka_sources.xml'deki macro'lardan gelir

-- ---- HAM ŞERİT VERİSİ ----
CREATE TABLE IF NOT EXISTS traffic.raw_lane_metrics
(
    run_id        String,
    scenario      LowCardinality(String),
    mode          LowCardinality(String),
    seed          UInt16,
    intersection  LowCardinality(String),
    tls_id        LowCardinality(String),
    program_id    LowCardinality(String),
    direction     LowCardinality(String),
    edge_id       String,
    lane_id       String,
    sim_time      Float32,
    event_ts      DateTime64(3),
    produced_at   DateTime64(3),
    vehicle_count UInt16,
    queue_length  UInt16,
    waiting_time  Float32,
    mean_speed    Float32,
    occupancy     Float32,
    ingested_at   DateTime64(3) DEFAULT now64(3)
)
ENGINE = MergeTree
ORDER BY (run_id, tls_id, lane_id, sim_time);

CREATE TABLE IF NOT EXISTS traffic.raw_lane_metrics_queue
(
    run_id String, scenario String, mode String, seed UInt16,
    intersection String, tls_id String, program_id String, direction String,
    edge_id String, lane_id String,
    sim_time Float32, event_time UInt64, produced_at UInt64,
    vehicle_count UInt16, queue_length UInt16,
    waiting_time Float32, mean_speed Float32, occupancy Float32
)
ENGINE = Kafka
SETTINGS kafka_broker_list = '{kafka_bootstrap}',
         kafka_topic_list = '{topic_raw}',
         kafka_group_name = 'clickhouse_raw',
         kafka_format = 'JSONEachRow',
         input_format_skip_unknown_fields = 1;

CREATE MATERIALIZED VIEW IF NOT EXISTS traffic.raw_lane_metrics_mv TO traffic.raw_lane_metrics AS
SELECT
    run_id, scenario, mode, seed, intersection, tls_id, program_id, direction, edge_id, lane_id,
    sim_time,
    fromUnixTimestamp64Milli(toInt64(event_time)) AS event_ts,
    fromUnixTimestamp64Milli(toInt64(produced_at)) AS produced_at,
    vehicle_count, queue_length, waiting_time, mean_speed, occupancy
FROM traffic.raw_lane_metrics_queue;

-- ---- PENCERE GÖSTERGELERİ (spark) ----
CREATE TABLE IF NOT EXISTS traffic.intersection_indicators
(
    run_id             String,
    scenario           LowCardinality(String),
    mode               LowCardinality(String),
    seed               UInt16,
    intersection       LowCardinality(String),
    tls_id             LowCardinality(String),
    program_id         LowCardinality(String),
    window_start       DateTime64(3),
    window_end         DateTime64(3),
    sim_time_start     Float32,
    sim_time_end       Float32,
    steps              UInt32,
    record_count       UInt32,
    main_queue         Float32,
    side_queue         Float32,
    main_wait          Float32,
    side_wait          Float32,
    max_lane_queue     UInt16,
    avg_speed          Float32,
    avg_occupancy      Float32,
    source_produced_at DateTime64(3),
    emitted_at         DateTime64(3),
    ingested_at        DateTime64(3) DEFAULT now64(3)
)
ENGINE = MergeTree
ORDER BY (run_id, tls_id, window_end);

CREATE TABLE IF NOT EXISTS traffic.intersection_indicators_queue
(
    run_id String, scenario String, mode String, seed UInt16,
    intersection String, tls_id String, program_id String,
    window_start UInt64, window_end UInt64,
    sim_time_start Float32, sim_time_end Float32, steps UInt32, record_count UInt32,
    main_queue Float32, side_queue Float32, main_wait Float32, side_wait Float32,
    max_lane_queue UInt16, avg_speed Float32, avg_occupancy Float32,
    source_produced_at UInt64, emitted_at UInt64
)
ENGINE = Kafka
SETTINGS kafka_broker_list = '{kafka_bootstrap}',
         kafka_topic_list = '{topic_indicators}',
         kafka_group_name = 'clickhouse_indicators',
         kafka_format = 'JSONEachRow',
         input_format_skip_unknown_fields = 1;

CREATE MATERIALIZED VIEW IF NOT EXISTS traffic.intersection_indicators_mv TO traffic.intersection_indicators AS
SELECT
    run_id, scenario, mode, seed, intersection, tls_id, program_id,
    fromUnixTimestamp64Milli(toInt64(window_start)) AS window_start,
    fromUnixTimestamp64Milli(toInt64(window_end)) AS window_end,
    sim_time_start, sim_time_end, steps, record_count,
    main_queue, side_queue, main_wait, side_wait, max_lane_queue, avg_speed, avg_occupancy,
    fromUnixTimestamp64Milli(toInt64(source_produced_at)) AS source_produced_at,
    fromUnixTimestamp64Milli(toInt64(emitted_at)) AS emitted_at
FROM traffic.intersection_indicators_queue;

-- ---- KARAR SERVİSİ DEĞERLENDİRMELERİ ----
CREATE TABLE IF NOT EXISTS traffic.intersection_states
(
    run_id             String,
    scenario           LowCardinality(String),
    mode               LowCardinality(String),
    seed               UInt16,
    intersection       LowCardinality(String),
    tls_id             LowCardinality(String),
    window_end         DateTime64(3),
    sim_time_end       Float32,
    main_level         LowCardinality(String),
    side_level         LowCardinality(String),
    level              LowCardinality(String),
    candidate_program  LowCardinality(String),
    consecutive        UInt16,
    active_program     LowCardinality(String),
    target_program     LowCardinality(String),
    decision           LowCardinality(String),
    source_produced_at DateTime64(3),
    decided_at         DateTime64(3),
    ingested_at        DateTime64(3) DEFAULT now64(3)
)
ENGINE = MergeTree
ORDER BY (run_id, tls_id, window_end);

CREATE TABLE IF NOT EXISTS traffic.intersection_states_queue
(
    run_id String, scenario String, mode String, seed UInt16,
    intersection String, tls_id String,
    window_end UInt64, sim_time_end Float32,
    main_level String, side_level String, level String, candidate_program String,
    consecutive UInt16, active_program String, target_program String, decision String,
    source_produced_at UInt64, decided_at UInt64
)
ENGINE = Kafka
SETTINGS kafka_broker_list = '{kafka_bootstrap}',
         kafka_topic_list = '{topic_states}',
         kafka_group_name = 'clickhouse_states',
         kafka_format = 'JSONEachRow',
         input_format_skip_unknown_fields = 1;

CREATE MATERIALIZED VIEW IF NOT EXISTS traffic.intersection_states_mv TO traffic.intersection_states AS
SELECT
    run_id, scenario, mode, seed, intersection, tls_id,
    fromUnixTimestamp64Milli(toInt64(window_end)) AS window_end,
    sim_time_end, main_level, side_level, level, candidate_program, consecutive,
    active_program, target_program, decision,
    fromUnixTimestamp64Milli(toInt64(source_produced_at)) AS source_produced_at,
    fromUnixTimestamp64Milli(toInt64(decided_at)) AS decided_at
FROM traffic.intersection_states_queue;

-- ---- UYGULANAN KONTROL KOMUTLARI ----
CREATE TABLE IF NOT EXISTS traffic.control_actions
(
    command_id         String,
    run_id             String,
    scenario           LowCardinality(String),
    mode               LowCardinality(String),
    seed               UInt16,
    intersection       LowCardinality(String),
    tls_id             LowCardinality(String),
    level              LowCardinality(String),
    previous_program   LowCardinality(String),
    program_id         LowCardinality(String),
    reason             String,
    applied            Bool,
    error              Nullable(String),
    decided_at         DateTime64(3),
    source_produced_at DateTime64(3),
    applied_at         DateTime64(3),
    applied_sim_time   Float32,
    control_latency_ms Nullable(Int64),
    e2e_latency_ms     Nullable(Int64),
    ingested_at        DateTime64(3) DEFAULT now64(3)
)
ENGINE = MergeTree
ORDER BY (run_id, tls_id, applied_at);

CREATE TABLE IF NOT EXISTS traffic.control_actions_queue
(
    command_id String, run_id String, scenario String, mode String, seed UInt16,
    intersection String, tls_id String, level String,
    previous_program Nullable(String), program_id String, reason String,
    applied Bool, error Nullable(String),
    produced_at UInt64, source_produced_at UInt64, applied_at UInt64, applied_sim_time Float32,
    control_latency_ms Nullable(Int64), e2e_latency_ms Nullable(Int64)
)
ENGINE = Kafka
SETTINGS kafka_broker_list = '{kafka_bootstrap}',
         kafka_topic_list = '{topic_actions}',
         kafka_group_name = 'clickhouse_actions',
         kafka_format = 'JSONEachRow',
         input_format_skip_unknown_fields = 1;

CREATE MATERIALIZED VIEW IF NOT EXISTS traffic.control_actions_mv TO traffic.control_actions AS
SELECT
    command_id, run_id, scenario, mode, seed, intersection, tls_id, level,
    ifNull(previous_program, '') AS previous_program, program_id, reason, applied, error,
    fromUnixTimestamp64Milli(toInt64(produced_at)) AS decided_at,
    fromUnixTimestamp64Milli(toInt64(source_produced_at)) AS source_produced_at,
    fromUnixTimestamp64Milli(toInt64(applied_at)) AS applied_at,
    applied_sim_time, control_latency_ms, e2e_latency_ms
FROM traffic.control_actions_queue;
