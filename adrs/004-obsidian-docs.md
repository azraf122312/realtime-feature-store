# ADR-004: Auto-generated Obsidian vault for living documentation

- **Status:** Accepted
- **Date:** 2026-01-16
- **Deciders:** Feature Platform team

## Context

Feature documentation rots when maintained by hand. We want docs that are always
current, navigable (feature → pipeline → runbook → ADR), and reviewable in PRs.

## Decision

Generate an **Obsidian vault** from the feature YAML contracts on every merge
(`obsidian-generator/generate.py`, Jinja2 templates). Notes carry YAML frontmatter
and bi-directional `[[wikilinks]]`. CI fails if the committed vault is stale.

## Consequences

- **+** Docs are a build artifact of the source of truth — cannot drift.
- **+** Bi-directional links give an explorable knowledge graph for free.
- **+** Markdown + frontmatter is diff-friendly and publishable to GitHub Pages.
- **−** Generation logic is another component to maintain and test.
- **−** Obsidian-specific syntax (wikilinks) is non-standard Markdown.

## Alternatives considered

- **MkDocs / Docusaurus** — good sites, but weaker bi-directional linking and
  graph view; heavier toolchain.
- **Confluence** — not version-controlled, drifts from code, poor review story.
