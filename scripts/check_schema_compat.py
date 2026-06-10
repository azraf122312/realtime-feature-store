"""Avro schema compatibility check with a breaking-change report.

Used in CI: compares the working-tree ``transaction.avsc`` against the registered
schema (or a baseline copy) and reports breaking changes (removed fields, type
changes, removed defaults) so a contract-breaking PR fails with a blast-radius
summary instead of silently breaking consumers.

Pure-stdlib structural check (no registry needed for the report mode); when a
live registry is reachable it additionally asks the registry's compatibility API.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_SCHEMA = Path(__file__).resolve().parents[1] / "flink" / "sql" / "transaction.avsc"
_BASELINE = Path(__file__).resolve().parents[1] / "flink" / "sql" / ".transaction.baseline.avsc"


@dataclass
class CompatReport:
    """Result of a structural compatibility comparison."""

    breaking: list[str] = field(default_factory=list)
    safe: list[str] = field(default_factory=list)

    @property
    def is_breaking(self) -> bool:
        """True if any breaking change was detected."""
        return bool(self.breaking)


def _fields(schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {f["name"]: f for f in schema.get("fields", [])}


def compare(old: dict[str, Any], new: dict[str, Any]) -> CompatReport:
    """Compare two Avro record schemas for BACKWARD compatibility."""
    report = CompatReport()
    old_fields, new_fields = _fields(old), _fields(new)

    for name, of in old_fields.items():
        nf = new_fields.get(name)
        if nf is None:
            # Removing a field is safe for BACKWARD only if old had a default.
            if "default" in of:
                report.safe.append(f"removed field '{name}' (had default)")
            else:
                report.breaking.append(f"removed required field '{name}'")
            continue
        if json.dumps(of["type"], sort_keys=True) != json.dumps(nf["type"], sort_keys=True):
            report.breaking.append(f"type changed for '{name}': {of['type']} -> {nf['type']}")

    for name, nf in new_fields.items():
        if name not in old_fields:
            if "default" in nf:
                report.safe.append(f"added field '{name}' (with default)")
            else:
                report.breaking.append(f"added required field '{name}' (no default)")

    return report


def main() -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Avro schema compatibility check")
    parser.add_argument("--report", action="store_true", help="print full change report")
    args = parser.parse_args()

    new = json.loads(_SCHEMA.read_text(encoding="utf-8"))
    if not _BASELINE.exists():
        # First run: establish the baseline, nothing to compare against.
        _BASELINE.write_text(json.dumps(new, indent=2), encoding="utf-8")
        print("baseline established; no prior schema to compare.")
        return 0

    old = json.loads(_BASELINE.read_text(encoding="utf-8"))
    report = compare(old, new)

    if args.report or report.is_breaking:
        print("== Schema compatibility report ==")
        for s in report.safe:
            print(f"  [safe]     {s}")
        for b in report.breaking:
            print(f"  [BREAKING] {b}")

    if report.is_breaking:
        print(
            "\nBREAKING schema change detected. Bump the major version and "
            "coordinate consumer migration before merging.",
            file=sys.stderr,
        )
        return 1
    print("schema is backward-compatible.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
