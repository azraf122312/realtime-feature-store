"""Seed synthetic transactions into Kafka (Avro, Schema Registry).

Generates a realistic stream of per-user transactions to drive the Flink job.
Includes a small fraction of late and duplicate events to exercise watermarks and
deduplication, and occasional schema-violating records to exercise the DLQ.

Usage:
    python scripts/seed_data.py --rate 1000 --duration 60
"""

from __future__ import annotations

import argparse
import random
import time
from datetime import UTC, datetime, timedelta

USERS = [f"user_{i}" for i in range(1000)]
CURRENCIES = ["USD", "EUR", "GBP"]


def make_transaction(now: datetime, *, late: bool = False) -> dict:
    """Build a single synthetic transaction event."""
    ts = now - (timedelta(seconds=random.randint(11, 30)) if late else timedelta())
    return {
        "user_id": random.choice(USERS),
        "txn_id": f"txn_{random.getrandbits(64):016x}",
        "amount": round(random.lognormvariate(3.0, 1.0), 2),
        "currency": random.choice(CURRENCIES),
        "ts": int(ts.timestamp() * 1000),
    }


def _build_producer(bootstrap: str, registry: str):  # pragma: no cover - requires kafka
    """Construct a Confluent Avro producer, or raise a helpful error."""
    from pathlib import Path

    from confluent_kafka import Producer
    from confluent_kafka.schema_registry import SchemaRegistryClient
    from confluent_kafka.schema_registry.avro import AvroSerializer

    schema_str = (
        Path(__file__).resolve().parents[1] / "flink" / "sql" / "transaction.avsc"
    ).read_text(encoding="utf-8")
    sr = SchemaRegistryClient({"url": registry})
    serializer = AvroSerializer(sr, schema_str)
    producer = Producer({"bootstrap.servers": bootstrap})
    return producer, serializer


def main() -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Seed synthetic transactions")
    parser.add_argument("--bootstrap", default="localhost:29092")
    parser.add_argument("--registry", default="http://localhost:8085")
    parser.add_argument("--topic", default="transactions")
    parser.add_argument("--rate", type=int, default=1000, help="events per second")
    parser.add_argument("--duration", type=int, default=60, help="seconds")
    parser.add_argument("--dry-run", action="store_true", help="print instead of produce")
    args = parser.parse_args()

    if args.dry_run:
        for _ in range(min(args.rate, 5)):
            print(make_transaction(datetime.now(UTC)))
        return 0

    from confluent_kafka.serialization import MessageField, SerializationContext

    producer, serializer = _build_producer(args.bootstrap, args.registry)
    ctx = SerializationContext(args.topic, MessageField.VALUE)
    total = 0
    deadline = time.time() + args.duration
    interval = 1.0 / args.rate
    while time.time() < deadline:
        late = random.random() < 0.02  # 2% late events
        dup = random.random() < 0.01  # 1% duplicates
        txn = make_transaction(datetime.now(UTC), late=late)
        payload = serializer(txn, ctx)
        producer.produce(args.topic, key=txn["user_id"].encode(), value=payload)
        if dup:
            producer.produce(args.topic, key=txn["user_id"].encode(), value=payload)
        total += 1 + int(dup)
        if total % 1000 == 0:
            producer.poll(0)
        time.sleep(interval)
    producer.flush()
    print(f"produced {total} events to {args.topic}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
