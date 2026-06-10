-- =====================================================================
-- Dead Letter Queue for schema violations.
--
-- The Confluent Avro deserializer rejects records that violate the
-- registered schema. We route those raw bytes to a DLQ topic so Soda Core
-- can alert on volume/rate and operators can replay after a fix.
--
-- This is registered alongside the main pipeline. The main 'transactions'
-- source is configured to surface deserialization failures; a side job
-- (or Flink's built-in error handling when using format error tolerance)
-- forwards the raw payloads here.
-- =====================================================================

CREATE TABLE transactions_raw (
  raw_key   BYTES,
  raw_value BYTES,
  topic     STRING METADATA FROM 'topic',
  partition INT    METADATA FROM 'partition',
  `offset`  BIGINT METADATA FROM 'offset',
  ts        TIMESTAMP_LTZ(3) METADATA FROM 'timestamp'
) WITH (
  'connector'                    = 'kafka',
  'topic'                        = 'transactions',
  'properties.bootstrap.servers' = 'kafka:9092',
  'properties.group.id'          = 'flink-dlq-sentinel',
  'scan.startup.mode'            = 'latest-offset',
  'format'                       = 'raw',
  'value.format'                 = 'raw'
);

CREATE TABLE dead_letter_queue (
  raw_value     BYTES,
  source_topic  STRING,
  source_offset BIGINT,
  reason        STRING,
  detected_at   TIMESTAMP_LTZ(3)
) WITH (
  'connector'                    = 'kafka',
  'topic'                        = 'transactions.dlq',
  'properties.bootstrap.servers' = 'kafka:9092',
  'format'                       = 'json'
);

-- A record is "suspect" if its Avro magic byte / schema id prefix is absent.
-- Confluent wire format = [magic byte 0x00][4-byte schema id][payload].
INSERT INTO dead_letter_queue
SELECT
  raw_value,
  topic                                   AS source_topic,
  `offset`                                AS source_offset,
  'avro-wire-format-violation'            AS reason,
  CURRENT_TIMESTAMP                       AS detected_at
FROM transactions_raw
WHERE raw_value IS NULL
   OR OCTET_LENGTH(raw_value) < 5
   OR SUBSTRING(raw_value FROM 1 FOR 1) <> X'00';
