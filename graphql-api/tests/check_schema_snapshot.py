"""Contract test: GraphQL schema regression guard.

Prints the current SDL and compares it to the committed snapshot
(``schema.graphql``). A diff means a (potentially breaking) API change and fails
CI until the snapshot is intentionally updated.

Usage:
    python graphql-api/tests/check_schema_snapshot.py          # check
    python graphql-api/tests/check_schema_snapshot.py --update  # refresh snapshot
"""

from __future__ import annotations

import sys
from pathlib import Path

_API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_API_ROOT))

from app.schema import schema  # noqa: E402

SNAPSHOT = _API_ROOT / "schema.graphql"


def main() -> int:
    """Compare or update the SDL snapshot. Returns a process exit code."""
    current = schema.as_str().strip() + "\n"
    update = "--update" in sys.argv

    if update or not SNAPSHOT.exists():
        SNAPSHOT.write_text(current, encoding="utf-8")
        print(f"snapshot written to {SNAPSHOT}")
        return 0

    committed = SNAPSHOT.read_text(encoding="utf-8")
    if committed != current:
        print("GraphQL schema drift detected. Run with --update to accept.")
        print("--- committed\n+++ current")
        return 1
    print("GraphQL schema matches snapshot.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
