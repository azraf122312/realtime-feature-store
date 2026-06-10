"""Feature view: user_7d_spend v1.0.0.

TTL = 8 days = feature TTL (7d) + 1 day buffer, matching the online-store TTL
set by the Redis materializer.
"""

from datetime import timedelta

from feast import FeatureView, Field
from feast.types import Float64, Int64

from data_sources.user_7d_spend import user_7d_spend_source
from entities.user import user

user_7d_spend_v1 = FeatureView(
    name="user_7d_spend",
    entities=[user],
    ttl=timedelta(days=8),
    online=True,
    source=user_7d_spend_source,
    schema=[
        Field(name="spend_7d", dtype=Float64, description="Sum of amounts in last 7 days"),
        Field(name="txn_count_7d", dtype=Int64, description="Count of txns in last 7 days"),
    ],
    tags={
        "domain": "fraud",
        "pii": "false",
        "criticality": "tier1",
        "owner": "fraud-team@company.com",
        "version": "v1.0.0",
    },
    description="Rolling 7-day spend per user, updated in real-time by the Flink job.",
)
