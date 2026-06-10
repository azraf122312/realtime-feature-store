"""Unit tests for the store layer, auth, and config (no GraphQL execution)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.config import Settings
from app.middleware.auth import resolve_team
from app.store.models import FeatureHealth
from app.store.monitoring import (
    MonitoringStore,
    classify_drift,
    ks_two_sample_p,
    population_stability_index,
)
from app.store.registry import Registry
from app.store.serving import ServingStore


# -- config ------------------------------------------------------------------
def test_parsed_api_keys_maps_key_to_team() -> None:
    s = Settings(api_keys="fraud-team:key1, risk-team:key2")
    parsed = s.parsed_api_keys()
    assert parsed == {"key1": "fraud-team", "key2": "risk-team"}


def test_parsed_api_keys_ignores_blanks() -> None:
    assert Settings(api_keys=" , ").parsed_api_keys() == {}


# -- auth --------------------------------------------------------------------
def test_resolve_team_unknown_key_is_none() -> None:
    assert resolve_team("definitely-not-a-key") is None


def test_resolve_team_missing_key_is_none() -> None:
    assert resolve_team(None) is None


# -- monitoring stats --------------------------------------------------------
def test_psi_zero_for_identical_distributions() -> None:
    sample = [float(i) for i in range(100)]
    assert population_stability_index(sample, sample) < 0.01


def test_psi_high_for_shifted_distribution() -> None:
    ref = [float(i) for i in range(100)]
    shifted = [float(i) + 1000 for i in range(100)]
    assert population_stability_index(ref, shifted) > 0.2


def test_psi_empty_inputs_return_zero() -> None:
    assert population_stability_index([], [1.0]) == 0.0


def test_ks_identical_high_p_value() -> None:
    sample = [float(i) for i in range(50)]
    assert ks_two_sample_p(sample, sample) > 0.05


def test_ks_empty_inputs_return_one() -> None:
    assert ks_two_sample_p([], []) == 1.0


@pytest.mark.parametrize(
    ("psi", "ks_p", "expected"),
    [(0.05, 0.5, "ok"), (0.15, 0.5, "warn"), (0.3, 0.5, "drift"), (0.05, 0.001, "drift")],
)
def test_classify_drift(psi: float, ks_p: float, expected: str) -> None:
    assert classify_drift(psi, ks_p) == expected


def test_monitoring_default_health_is_healthy() -> None:
    store = MonitoringStore()
    health = store.feature_health("unknown")
    assert health.status == "healthy"
    assert health.feature == "unknown"


def test_monitoring_returns_injected_health() -> None:
    store = MonitoringStore(
        health={
            "f": FeatureHealth(
                feature="f", freshness_seconds=1, online_row_count=2, null_rate=0.0, status="stale"
            )
        }
    )
    assert store.feature_health("f").status == "stale"


# -- serving -----------------------------------------------------------------
@pytest.mark.asyncio
async def test_serving_online_returns_seeded_values() -> None:
    store = ServingStore(
        seed={"v:k1": {"spend_7d": 9.0, "event_timestamp": "2026-01-01T00:00:00+00:00"}}
    )
    vec = await store.online_vector("v", "k1", ["spend_7d"])
    assert vec.values["spend_7d"] == 9.0
    assert vec.event_timestamp == datetime(2026, 1, 1, tzinfo=UTC)


@pytest.mark.asyncio
async def test_serving_online_missing_key_returns_nulls() -> None:
    store = ServingStore(seed={})
    vec = await store.online_vector("v", "missing", ["spend_7d"])
    assert vec.values == {"spend_7d": None}
    assert vec.event_timestamp is None


@pytest.mark.asyncio
async def test_point_in_time_masks_future() -> None:
    store = ServingStore(
        seed={"v:k": {"spend_7d": 5.0, "event_timestamp": "2026-06-01T00:00:00+00:00"}}
    )
    vec = await store.point_in_time_vector("v", "k", ["spend_7d"], datetime(2026, 1, 1, tzinfo=UTC))
    assert vec.values["spend_7d"] is None


@pytest.mark.asyncio
async def test_point_in_time_returns_past() -> None:
    store = ServingStore(
        seed={"v:k": {"spend_7d": 5.0, "event_timestamp": "2026-01-01T00:00:00+00:00"}}
    )
    vec = await store.point_in_time_vector("v", "k", ["spend_7d"], datetime(2026, 6, 1, tzinfo=UTC))
    assert vec.values["spend_7d"] == 5.0


# -- registry ----------------------------------------------------------------
def test_registry_unknown_feature_is_none(stores: object) -> None:
    reg: Registry = stores.registry  # type: ignore[attr-defined]
    assert reg.feature("does_not_exist") is None


def test_registry_filters_by_tier(stores: object) -> None:
    reg: Registry = stores.registry  # type: ignore[attr-defined]
    assert reg.features(tier="tier1")
    assert reg.features(tier="tier99") == []


def test_registry_features_for_entity(stores: object) -> None:
    reg: Registry = stores.registry  # type: ignore[attr-defined]
    feats = list(reg.features_for_entity("user"))
    assert any(f.name == "user_7d_spend" for f in feats)
