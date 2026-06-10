"""Data sources backing the feature views.

The offline source points at the Parquet output of the Flink job. The online
store is populated by upsert-kafka -> Redis materializer, but Feast also knows
how to read this source for point-in-time historical joins and backfills.
"""

from feast import FileSource
from feast.data_format import ParquetFormat

user_7d_spend_source = FileSource(
    name="user_7d_spend_source",
    path="data/offline/user_7d_spend",
    file_format=ParquetFormat(),
    timestamp_field="event_timestamp",
    created_timestamp_column="created_timestamp",
    description="Parquet sink of the Flink user_7d_spend feature, partitioned by date.",
)
