"""Generate an Obsidian vault from the Feast feature repo.

Reads feature YAML contracts (and entity metadata) and renders one note per
feature version plus entity notes, an index, and stub pipeline/runbook/ADR links.
Notes carry YAML frontmatter and bi-directional ``[[wikilinks]]`` so Obsidian's
graph view shows feature -> pipeline -> runbook -> ADR relationships.

Usage:
    python obsidian-generator/generate.py --repo feast/feature_repo --out docs/obsidian-vault
"""

from __future__ import annotations

import argparse
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

_TEMPLATES = Path(__file__).resolve().parent / "templates"
_PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _env() -> Environment:
    """Build the Jinja2 environment for note templates."""
    return Environment(
        loader=FileSystemLoader(_TEMPLATES),
        autoescape=select_autoescape(disabled_extensions=("md.j2",), default=False),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )


def load_features(repo: Path) -> list[dict[str, Any]]:
    """Load all feature YAML contracts from ``<repo>/features``."""
    feature_dir = repo / "features"
    features: list[dict[str, Any]] = []
    for yml in sorted(feature_dir.glob("*.yaml")):
        features.append(yaml.safe_load(yml.read_text(encoding="utf-8")))
    return features


def write(path: Path, content: str) -> None:
    """Write ``content`` to ``path``, creating parents as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def generate(repo: Path, out: Path) -> list[Path]:
    """Generate the full vault and return the list of written paths."""
    env = _env()
    now = datetime.now(UTC).isoformat()
    features = load_features(repo)
    written: list[Path] = []

    feature_tpl = env.get_template("feature.md.j2")
    entity_tpl = env.get_template("entity.md.j2")
    index_tpl = env.get_template("index.md.j2")

    # One note per feature version.
    entities: dict[str, list[dict[str, Any]]] = {}
    for feat in features:
        entities.setdefault(feat["entity"], []).append(feat)
        note = feature_tpl.render(f=feat, generated=now)
        path = out / "01-Features" / f"{feat['name']}.{feat['version']}.md"
        write(path, note)
        written.append(path)

    # One note per entity.
    for name, feats in entities.items():
        note = entity_tpl.render(name=name, features=feats, generated=now)
        path = out / "02-Entities" / f"{name}.md"
        write(path, note)
        written.append(path)

    # Pipeline notes (so feature -> pipeline wikilinks resolve).
    pipeline_tpl = env.get_template("pipeline.md.j2")
    pipelines = [
        {
            "name": "flink-transactions",
            "title": "Flink — transactions → user_7d_spend",
            "description": "Event-time streaming job with watermarks, dedup, and a "
            "7-day rolling window. Exactly-once via checkpointing.",
            "source": "flink/sql/feature_pipeline.sql",
        },
        {
            "name": "airflow-backfill",
            "title": "Airflow — dynamic feature backfill",
            "description": "Idempotent, parameterized backfill (feature + version + "
            "date range) with dynamic task mapping per day partition.",
            "source": "airflow/dags/backfill_dag.py",
        },
    ]
    for p in pipelines:
        note = pipeline_tpl.render(**p, features=features, generated=now)
        path = out / "03-Pipelines" / f"{p['name']}.md"
        write(path, note)
        written.append(path)

    # Fold the hand-authored runbooks and ADRs into the vault so their links
    # resolve and the vault is a single navigable artifact.
    written += _copy_tree(_PROJECT_ROOT / "monitoring" / "runbooks", out / "04-Runbooks")
    written += _copy_tree(_PROJECT_ROOT / "adrs", out / "05-ADRs")

    # Index.
    index = index_tpl.render(features=features, entities=list(entities), generated=now)
    write(out / "00-Index.md", index)
    written.append(out / "00-Index.md")

    return written


def _copy_tree(src: Path, dest: Path) -> list[Path]:
    """Copy all ``*.md`` files from ``src`` into ``dest``; return written paths."""
    written: list[Path] = []
    if not src.is_dir():
        return written
    dest.mkdir(parents=True, exist_ok=True)
    for md in sorted(src.glob("*.md")):
        target = dest / md.name
        shutil.copyfile(md, target)
        written.append(target)
    return written


def main() -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Generate Obsidian vault from Feast repo")
    parser.add_argument("--repo", default="feast/feature_repo", type=Path)
    parser.add_argument("--out", default="docs/obsidian-vault", type=Path)
    args = parser.parse_args()

    written = generate(args.repo, args.out)
    print(f"Generated {len(written)} notes into {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
