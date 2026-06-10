"""Apply Feast feature definitions with validation (used in CI and `make feast-apply`).

Runs ``feast apply`` against the feature_repo and fails loudly on registry or
validation errors so a broken feature definition never reaches the registry.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parent / "feature_repo"


def main() -> int:
    """Apply the feature repo; return the subprocess exit code."""
    print(f"applying Feast repo at {_REPO}")
    result = subprocess.run(  # noqa: S603 - fixed args, trusted input
        [sys.executable, "-m", "feast", "apply"],
        cwd=_REPO,
        check=False,
    )
    if result.returncode != 0:
        print("feast apply failed", file=sys.stderr)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
