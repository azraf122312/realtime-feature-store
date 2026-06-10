"""Tests for the Obsidian vault generator."""

from __future__ import annotations

import sys
from pathlib import Path

_GEN_ROOT = Path(__file__).resolve().parents[1]
_PROJECT_ROOT = _GEN_ROOT.parent
sys.path.insert(0, str(_GEN_ROOT))

import generate  # noqa: E402


def test_generate_creates_feature_entity_and_index(tmp_path: Path) -> None:
    """Generation produces a feature note, entity note, and index."""
    out = tmp_path / "vault"
    written = generate.generate(_PROJECT_ROOT / "feast" / "feature_repo", out)

    feature_note = out / "01-Features" / "user_7d_spend.v1.0.0.md"
    entity_note = out / "02-Entities" / "user.md"
    index = out / "00-Index.md"

    assert feature_note in written
    assert entity_note.exists()
    assert index.exists()


def test_feature_note_has_frontmatter_and_links(tmp_path: Path) -> None:
    """Generated feature note carries frontmatter and bi-directional links."""
    out = tmp_path / "vault"
    generate.generate(_PROJECT_ROOT / "feast" / "feature_repo", out)
    text = (out / "01-Features" / "user_7d_spend.v1.0.0.md").read_text(encoding="utf-8")

    assert text.startswith("---")
    assert "feature: user_7d_spend" in text
    assert "[[02-Entities/user]]" in text
    assert "[[04-Runbooks/feature-drift-alert]]" in text
    assert "| `spend_7d` | DOUBLE |" in text
