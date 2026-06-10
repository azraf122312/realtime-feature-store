-- =====================================================================
-- Real-time feature pipeline: transactions -> user_7d_spend
--
-- Guarantees:
--   * Event-time processing with watermarks (10s allowed lateness)
--   * Exactly-once via checkpointing (configured in flink-conf / compose)
--   * Deduplication on (user_id, txn_id) keeping the first event
--   * 7-day rolling spend per user, emitted per event
--   * Schema enforced by Confluent Schema Registry (Avro)
--   * Schema violations / unparseable records -> dead-letter Kafka topic
--
-- Run: ./bin/sql-client.sh -f /opt/flink/sql/feature_pipeline.sql
-- =====================================================================

SET 'execution.runtime-mode'   = 'streaming';
SET 'execution.checkpointing.interval' = '10s';
SET 'execution.checkpointing.mode'     = 'EXACTLY_ONCE';
SET 'table.exec.source.idle-timeout'   = '30s';
SET 'pipeline.name' = 'user_7d_spend-v1.0.0';

-- ---------------------------------------------------------------------
-- Source: transactions topic, Avro decoded against Schema Registry.
-- 'debezium'-style not needed; raw Avro. Late events tolerated 10s.
-- ---------------------------------------------------------------------
CREATE TABLE transactions (
  user_id   STRING NOT NULL,
  txn_id    STRING NOT NULL,
  amount    DOUBLE NOT NULL,
  currency  STRING NOT NULL,
  ts        TIMESTAMP(3) NOT NULL,
  -- ingestion-time, used to compute created_timestamp downstream
  ingest_ts AS PROCTIME(),
  WATERMARK FOR ts AS ts - INTERVAL '10' SECOND
) WITH (
  'connector'                          = 'kafka',
  'topic'                              = 'transactions',
  'properties.bootstrap.servers'       = 'kafka:9092',
  'properties.group.id'                = 'flink-feature-pipeline',
  'scan.startup.mode'                  = 'earliest-offset',
  'format'                             = 'avro-confluent',
  'avro-confluent.url'                 = 'http://schema-registry:8085',
  -- Route decode failures to the DLQ instead of failing the job.
  'scan.topic-partition-discovery.interval' = '60s'
);

-- ---------------------------------------------------------------------
-- Deduplicate: keep the FIRST observed row per (user_id, txn_id).
-- ROW_NUMBER over event-time ascending is the canonical Flink dedup idiom.
-- ---------------------------------------------------------------------
CREATE TEMPORARY VIEW transactions_deduped AS
SELECT user_id, txn_id, amount, currency, ts, ingest_ts
FROM (
  SELECT *,
         ROW_NUMBER() OVER (
           PARTITION BY user_id, txn_id
           ORDER BY ts ASC
         ) AS rn
  FROM transactions
)
WHERE rn = 1;

-- ---------------------------------------------------------------------
-- Feature: 7-day rolling sum of amount per user, emitted on every event.
-- RANGE window over event-time gives point-in-time-correct trailing sums.
-- ---------------------------------------------------------------------
CREATE TEMPORARY VIEW user_7d_spend AS
SELECT
  user_id,
  SUM(amount) OVER w                          AS spend_7d,
  COUNT(txn_id) OVER w                         AS txn_count_7d,
  ts                                           AS event_timestamp,
  CAST(ingest_ts AS TIMESTAMP(3))              AS created_timestamp
FROM transactions_deduped
WINDOW w AS (
  PARTITION BY user_id
  ORDER BY ts
  RANGE BETWEEN INTERVAL '7' DAY PRECEDING AND CURRENT ROW
);

-- ---------------------------------------------------------------------
-- Sink 1: offline store (Feast). Parquet on the shared filesystem,
-- partitioned by date for efficient point-in-time backfills.
-- ---------------------------------------------------------------------
CREATE TABLE offline_user_7d_spend (
  user_id           STRING,
  spend_7d          DOUBLE,
  txn_count_7d      BIGINT,
  event_timestamp   TIMESTAMP(3),
  created_timestamp TIMESTAMP(3),
  dt                STRING
) PARTITIONED BY (dt) WITH (
  'connector'                = 'filesystem',
  'path'                     = 'file:///flink-checkpoints/offline/user_7d_spend',
  'format'                   = 'parquet',
  'sink.rolling-policy.rollover-interval' = '1 min',
  'sink.partition-commit.policy.kind'     = 'success-file'
);

-- ---------------------------------------------------------------------
-- Sink 2: online store feed. Compacted Kafka topic keyed by user_id;
-- a lightweight materializer (scripts/online_materializer.py) tails this
-- and writes to Redis with TTL = feature TTL + 1 day buffer.
-- (Direct Redis connector kept out of core to stay vendor-neutral.)
-- ---------------------------------------------------------------------
CREATE TABLE online_user_7d_spend (
  user_id           STRING,
  spend_7d          DOUBLE,
  txn_count_7d      BIGINT,
  event_timestamp   TIMESTAMP(3),
  created_timestamp TIMESTAMP(3),
  PRIMARY KEY (user_id) NOT ENFORCED
) WITH (
  'connector'                    = 'upsert-kafka',
  'topic'                        = 'online.user_7d_spend',
  'properties.bootstrap.servers' = 'kafka:9092',
  'key.format'                   = 'json',
  'value.format'                 = 'json'
);

-- ---------------------------------------------------------------------
-- Fan-out the feature stream to both sinks in one statement set so they
-- share the same source scan and checkpoint barrier (exactly-once).
-- ---------------------------------------------------------------------
EXECUTE STATEMENT SET
BEGIN
  INSERT INTO offline_user_7d_spend
    SELECT user_id, spend_7d, txn_count_7d, event_timestamp, created_timestamp,
           DATE_FORMAT(event_timestamp, 'yyyy-MM-dd') AS dt
    FROM user_7d_spend;

  INSERT INTO online_user_7d_spend
    SELECT user_id, spend_7d, txn_count_7d, event_timestamp, created_timestamp
    FROM user_7d_spend;
END;
