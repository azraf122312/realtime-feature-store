"""Materialize the Flink online feature stream into Redis with TTL.

Tails the compacted ``online.user_7d_spend`` Kafka topic and writes each feature
row to Redis under the Feast online key with TTL = feature TTL + 1 day buffer.
This keeps the Flink job vendor-neutral (no Redis connector) while honoring the
TTL contract documented in the feature YAML.

Usage:
    python scripts/online_materializer.py --view user_7d_spend --ttl-days 8
"""

from __future__ import annotations

import argparse
import json

_DEFAULT_TTL_DAYS = 8  # feature TTL (7d) + 1 day buffer


def online_key(view: str, user_id: str) -> str:
    """Return the Redis key for a feature view + entity key."""
    return f"feast:{view}:{user_id}"


def main() -> int:  # pragma: no cover - requires kafka + redis
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Materialize online features to Redis")
    parser.add_argument("--bootstrap", default="localhost:29092")
    parser.add_argument("--redis-url", default="redis://localhost:6379/0")
    parser.add_argument("--view", default="user_7d_spend")
    parser.add_argument("--ttl-days", type=int, default=_DEFAULT_TTL_DAYS)
    args = parser.parse_args()

    import redis
    from confluent_kafka import Consumer

    r = redis.from_url(args.redis_url)
    consumer = Consumer(
        {
            "bootstrap.servers": args.bootstrap,
            "group.id": f"materializer-{args.view}",
            "auto.offset.reset": "earliest",
        }
    )
    consumer.subscribe([f"online.{args.view}"])
    ttl_seconds = args.ttl_days * 86400

    try:
        while True:
            msg = consumer.poll(1.0)
            if msg is None or msg.error():
                continue
            row = json.loads(msg.value())
            r.set(
                online_key(args.view, row["user_id"]),
                json.dumps(row),
                ex=ttl_seconds,
            )
    except KeyboardInterrupt:
        pass
    finally:
        consumer.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
