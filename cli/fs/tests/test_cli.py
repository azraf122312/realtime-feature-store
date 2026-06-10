"""Tests for the ``fs`` CLI using a fake GraphQL client."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_CLI_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_CLI_ROOT))

import pytest
from fs import main as cli
from fs.client import FeatureStoreClient


class FakeClient(FeatureStoreClient):
    """A client that returns canned responses instead of hitting the network."""

    def __init__(self, response: dict[str, Any]) -> None:
        super().__init__(endpoint="http://test/graphql")
        self._response = response
        self.last_query: str | None = None
        self.last_vars: dict[str, Any] | None = None

    def execute(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        self.last_query = query
        self.last_vars = variables
        return self._response


def test_features_list_renders_table(capsys: pytest.CaptureFixture[str]) -> None:
    client = FakeClient(
        {
            "features": {
                "totalCount": 1,
                "edges": [
                    {
                        "node": {
                            "name": "user_7d_spend",
                            "version": "v1.0.0",
                            "status": "production",
                            "owner": "fraud-team",
                        }
                    }
                ],
            }
        }
    )
    args = cli.build_parser().parse_args(["features", "list", "--domain", "fraud"])
    rc = args.func(client, args)
    out = capsys.readouterr().out
    assert rc == 0
    assert "user_7d_spend" in out
    assert "1 feature(s)" in out
    assert client.last_vars == {"f": {"domain": "fraud", "tier": None}}


def test_features_get_not_found(capsys: pytest.CaptureFixture[str]) -> None:
    client = FakeClient({"feature": None})
    args = cli.build_parser().parse_args(["features", "get", "nope"])
    assert args.func(client, args) == 1


def test_drift_exit_code_signals_status() -> None:
    client = FakeClient(
        {"driftReport": {"psi": 0.3, "ksPValue": 0.001, "status": "drift", "computedAt": "x"}}
    )
    args = cli.build_parser().parse_args(["drift", "user_7d_spend"])
    assert args.func(client, args) == 2  # non-zero so CI/scripts can gate on drift


def test_serve_builds_default_feature_spec() -> None:
    client = FakeClient({"featureVector": []})
    args = cli.build_parser().parse_args(
        ["serve", "user_7d_spend", "--entity", "user", "--key", "user_42"]
    )
    args.func(client, args)
    assert client.last_vars is not None
    assert client.last_vars["feats"] == ["user_7d_spend:spend_7d"]
