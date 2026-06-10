FROM flink:1.19-scala_2.12-java17

# Connectors required by feature_pipeline.sql: Kafka, Avro/Confluent, Parquet.
ARG FLINK_VERSION=1.19.0
ARG KAFKA_CONNECTOR=3.2.0-1.19

WORKDIR /opt/flink/lib

RUN set -eux; \
    base="https://repo1.maven.org/maven2"; \
    curl -fSL -o flink-sql-connector-kafka.jar \
      "${base}/org/apache/flink/flink-sql-connector-kafka/${KAFKA_CONNECTOR}/flink-sql-connector-kafka-${KAFKA_CONNECTOR}.jar"; \
    curl -fSL -o flink-sql-avro-confluent-registry.jar \
      "${base}/org/apache/flink/flink-sql-avro-confluent-registry/${FLINK_VERSION}/flink-sql-avro-confluent-registry-${FLINK_VERSION}.jar"; \
    curl -fSL -o flink-parquet.jar \
      "${base}/org/apache/flink/flink-parquet/${FLINK_VERSION}/flink-parquet-${FLINK_VERSION}.jar"

# Expose Prometheus metrics for Grafana SLO dashboards.
RUN cp /opt/flink/opt/flink-metrics-prometheus-*.jar /opt/flink/lib/

COPY sql /opt/flink/sql

WORKDIR /opt/flink
