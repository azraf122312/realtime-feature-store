"""``fs`` — feature-store CLI for data scientists.

Discover, inspect, and consume features without touching infrastructure.

Examples:
--------
    fs features list --domain fraud
    fs features get user_7d_spend
    fs serve user_7d_spend --entity user --key user_42 --as-of 2026-06-01T00:00:00Z
    fs drift user_7d_spend --window P7D
    fs backfill user_7d_spend --version v1.0.0 --start 2026-01-01 --end 2026-01-07
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from fs.client import FeatureStoreClient, GraphQLError


def _table(rows: list[dict[str, Any]], columns: list[str]) -> str:
    """Render a list of dicts as a fixed-width table."""
    if not rows:
        return "(no results)"
    widths = {c: max(len(c), *(len(str(r.get(c, ""))) for r in rows)) for c in columns}
    header = "  ".join(c.ljust(widths[c]) for c in columns)
    sep = "  ".join("-" * widths[c] for c in columns)
    body = "\n".join("  ".join(str(r.get(c, "")).ljust(widths[c]) for c in columns) for r in rows)
    return f"{header}\n{sep}\n{body}"


def cmd_features_list(client: FeatureStoreClient, args: argparse.Namespace) -> int:
    """List features with optional domain/tier filters."""
    data = client.execute(
        """
        query($f: FeatureFilter) {
          features(filter: $f) {
            totalCount
            edges { node { name version status owner } }
          }
        }
        """,
        {"f": {"domain": args.domain, "tier": args.tier}},
    )
    rows = [e["node"] for e in data["features"]["edges"]]
    print(_table(rows, ["name", "version", "status", "owner"]))
    print(f"\n{data['features']['totalCount']} feature(s)")
    return 0


def cmd_features_get(client: FeatureStoreClient, args: argparse.Namespace) -> int:
    """Show full metadata for a single feature."""
    data = client.execute(
        """
        query($n: String!, $v: String) {
          feature(name: $n, version: $v) {
            name version status owner ttl description
            entity { name joinKeys }
            schema { name type description }
            lineage { upstream pipeline downstream }
          }
        }
        """,
        {"n": args.name, "v": args.version},
    )
    feat = data["feature"]
    if feat is None:
        print(f"feature '{args.name}' not found", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(feat, indent=2))
        return 0
    ent = feat["entity"]
    print(f"{feat['name']} {feat['version']}  [{feat['status']}]")
    print(f"  owner:   {feat['owner']}")
    print(f"  ttl:     {feat['ttl']}")
    print(f"  entity:  {ent['name']} (join keys: {', '.join(ent['joinKeys'])})")
    print(f"  about:   {feat['description']}")
    print("\n  schema:")
    for s in feat["schema"]:
        print(f"    - {s['name']}: {s['type']}  # {s['description']}")
    lin = feat["lineage"]
    if lin:
        print(f"\n  pipeline: {lin['pipeline']}")
        print(f"  upstream: {', '.join(lin['upstream'])}")
        print(f"  downstream: {', '.join(lin['downstream'])}")
    return 0


def cmd_serve(client: FeatureStoreClient, args: argparse.Namespace) -> int:
    """Fetch a (point-in-time) feature vector for an entity row."""
    data = client.execute(
        """
        query($rows: [EntityRowInput!]!, $feats: [String!]!, $asOf: DateTime) {
          featureVector(entityRows: $rows, features: $feats, asOf: $asOf) {
            entityKey values eventTimestamp
          }
        }
        """,
        {
            "rows": [{"entity": args.entity, "key": args.key}],
            "feats": args.features or [f"{args.name}:spend_7d"],
            "asOf": args.as_of,
        },
    )
    print(json.dumps(data["featureVector"], indent=2))
    return 0


def cmd_drift(client: FeatureStoreClient, args: argparse.Namespace) -> int:
    """Show the latest drift report for a feature."""
    data = client.execute(
        """
        query($f: String!, $w: String!) {
          driftReport(feature: $f, window: $w) { psi ksPValue status computedAt }
        }
        """,
        {"f": args.name, "w": args.window},
    )
    r = data["driftReport"]
    icon = {"ok": "OK", "warn": "WARN", "drift": "DRIFT"}.get(r["status"], "?")
    print(f"[{icon}] {args.name}  PSI={r['psi']}  KS_p={r['ksPValue']}  ({r['computedAt']})")
    return 0 if r["status"] == "ok" else 2


def cmd_backfill(client: FeatureStoreClient, args: argparse.Namespace) -> int:
    """Trigger a backfill for a feature/version/date range."""
    data = client.execute(
        """
        mutation($f: String!, $v: String!, $s: DateTime!, $e: DateTime!) {
          triggerBackfill(feature: $f, version: $v, start: $s, end: $e) {
            dagRunId status
          }
        }
        """,
        {"f": args.name, "v": args.version, "s": args.start, "e": args.end},
    )
    job = data["triggerBackfill"]
    print(f"backfill {job['status']}: {job['dagRunId']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Construct the argument parser for the ``fs`` CLI."""
    p = argparse.ArgumentParser(prog="fs", description="Feature-store CLI for data scientists")
    p.add_argument("--endpoint", help="GraphQL endpoint (default: $FS_ENDPOINT)")
    p.add_argument("--api-key", help="API key (default: $FS_API_KEY)")
    sub = p.add_subparsers(dest="command", required=True)

    feats = sub.add_parser("features", help="discover features").add_subparsers(
        dest="subcommand", required=True
    )
    lst = feats.add_parser("list", help="list features")
    lst.add_argument("--domain")
    lst.add_argument("--tier")
    lst.set_defaults(func=cmd_features_list)

    get = feats.add_parser("get", help="show one feature")
    get.add_argument("name")
    get.add_argument("--version")
    get.add_argument("--json", action="store_true")
    get.set_defaults(func=cmd_features_get)

    serve = sub.add_parser("serve", help="fetch a feature vector")
    serve.add_argument("name")
    serve.add_argument("--entity", required=True)
    serve.add_argument("--key", required=True)
    serve.add_argument("--as-of")
    serve.add_argument("--features", nargs="*")
    serve.set_defaults(func=cmd_serve)

    drift = sub.add_parser("drift", help="show drift report")
    drift.add_argument("name")
    drift.add_argument("--window", default="P7D")
    drift.set_defaults(func=cmd_drift)

    bf = sub.add_parser("backfill", help="trigger a backfill")
    bf.add_argument("name")
    bf.add_argument("--version", required=True)
    bf.add_argument("--start", required=True)
    bf.add_argument("--end", required=True)
    bf.set_defaults(func=cmd_backfill)

    return p


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)
    client = FeatureStoreClient(endpoint=args.endpoint, api_key=args.api_key)
    try:
        return int(args.func(client, args))
    except GraphQLError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
