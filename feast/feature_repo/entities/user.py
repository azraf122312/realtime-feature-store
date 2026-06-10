"""Entity definitions for the feature store."""

from feast import Entity
from feast.value_type import ValueType

user = Entity(
    name="user",
    join_keys=["user_id"],
    value_type=ValueType.STRING,
    description="An end user. Join key is a hashed, non-PII identifier.",
    tags={"domain": "fraud", "pii": "false"},
)
