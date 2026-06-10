"""Register the Transaction Avro schema with Confluent Schema Registry.

Registers under subject ``transactions-value`` (TopicNameStrategy). Idempotent:
re-registering an identical schema is a no-op; an incompatible schema is rejected
by the registry's BACKWARD compatibility setting.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

_SCHEMA = Path(__file__).resolve().parents[1] / "flink" / "sql" / "transaction.avsc"


def register(registry_url: str, subject: str, schema_path: Path) -> int:
    """Register the schema under ``subject``; return the schema id."""
    schema_str = schema_path.read_text(encoding="utf-8")
    body = json.dumps({"schema": schema_str, "schemaType": "AVRO"}).encode("utf-8")
    url = f"{registry_url}/subjects/{subject}/versions"
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/vnd.schemaregistry.v1+json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 - trusted registry
        payload = json.loads(resp.read().decode("utf-8"))
    return int(payload["id"])


def main() -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Register the Transaction Avro schema")
    parser.add_argument("--registry-url", default="http://localhost:8085")
    parser.add_argument("--subject", default="transactions-value")
    args = parser.parse_args()

    try:
        schema_id = register(args.registry_url, args.subject, _SCHEMA)
    except urllib.error.HTTPError as exc:  # pragma: no cover - network
        print(f"registration failed ({exc.code}): {exc.read().decode()}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:  # pragma: no cover - network
        print(f"cannot reach registry: {exc}", file=sys.stderr)
        return 1
    print(f"registered {args.subject} -> schema id {schema_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
