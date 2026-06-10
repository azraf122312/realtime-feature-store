"""Feature health and drift monitoring.

PSI (Population Stability Index) and a two-sample KS test quantify distribution
shift between a reference window and the current window. The Airflow quality DAG
persists these; the API exposes the most recent values for self-serve queries.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import UTC, datetime

from app.store.models import DriftReport, FeatureHealth

_PSI_WARN = 0.1
_PSI_DRIFT = 0.2
_KS_DRIFT_P = 0.01


def population_stability_index(
    reference: Sequence[float], current: Sequence[float], buckets: int = 10
) -> float:
    """Compute PSI between a reference and current sample.

    PSI < 0.1 = no significant shift, 0.1-0.2 = moderate, > 0.2 = significant.
    Uses quantile bucketing on the reference distribution.
    """
    if not reference or not current:
        return 0.0
    ordered = sorted(reference)
    n = len(ordered)
    edges = [ordered[min(int(i * n / buckets), n - 1)] for i in range(1, buckets)]

    def bucketize(xs: Sequence[float]) -> list[float]:
        counts = [0] * buckets
        for x in xs:
            idx = 0
            while idx < len(edges) and x > edges[idx]:
                idx += 1
            counts[idx] += 1
        total = len(xs)
        # Laplace smoothing to avoid div-by-zero / log(0).
        return [(c + 1e-6) / (total + 1e-6 * buckets) for c in counts]

    ref_p = bucketize(reference)
    cur_p = bucketize(current)
    return sum((c - r) * math.log(c / r) for r, c in zip(ref_p, cur_p, strict=True))


def ks_two_sample_p(reference: Sequence[float], current: Sequence[float]) -> float:
    """Approximate two-sample Kolmogorov-Smirnov p-value.

    Computes the KS statistic D and the asymptotic p-value. Adequate for drift
    alerting; for rigorous stats use scipy in the Airflow DAG.
    """
    if not reference or not current:
        return 1.0
    a, b = sorted(reference), sorted(current)
    all_vals = sorted(set(a) | set(b))

    def cdf(sample: list[float], x: float) -> float:
        lo, hi = 0, len(sample)
        while lo < hi:
            mid = (lo + hi) // 2
            if sample[mid] <= x:
                lo = mid + 1
            else:
                hi = mid
        return lo / len(sample)

    d = max(abs(cdf(a, x) - cdf(b, x)) for x in all_vals)
    if d == 0.0:
        # Identical empirical distributions: cannot reject the null.
        return 1.0
    n, m = len(a), len(b)
    en = math.sqrt(n * m / (n + m))
    lam = (en + 0.12 + 0.11 / en) * d
    # Asymptotic Kolmogorov distribution tail.
    p: float = 2.0 * sum((-1) ** (k - 1) * math.exp(-2 * (lam**2) * (k**2)) for k in range(1, 101))
    return max(0.0, min(1.0, p))


def classify_drift(psi: float, ks_p: float) -> str:
    """Map PSI + KS p-value to an alert status."""
    if psi > _PSI_DRIFT or ks_p < _KS_DRIFT_P:
        return "drift"
    if psi > _PSI_WARN:
        return "warn"
    return "ok"


class MonitoringStore:
    """Computes drift/health on demand from supplied samples.

    In production the samples are pulled from the offline store; for tests and
    local use, samples can be injected directly.
    """

    def __init__(
        self,
        samples: dict[str, tuple[list[float], list[float]]] | None = None,
        health: dict[str, FeatureHealth] | None = None,
    ) -> None:
        self._samples = samples or {}
        self._health = health or {}

    def drift_report(self, feature: str, window: str) -> DriftReport:
        """Compute a drift report for ``feature`` over ``window`` (ISO-8601 duration)."""
        reference, current = self._samples.get(feature, ([], []))
        psi = population_stability_index(reference, current)
        ks_p = ks_two_sample_p(reference, current)
        return DriftReport(
            feature=feature,
            window=window,
            psi=round(psi, 4),
            ks_p_value=round(ks_p, 4),
            status=classify_drift(psi, ks_p),
            computed_at=datetime.now(UTC),
        )

    def feature_health(self, feature: str) -> FeatureHealth:
        """Return the most recent health snapshot for a feature."""
        return self._health.get(
            feature,
            FeatureHealth(
                feature=feature,
                freshness_seconds=0.0,
                online_row_count=0,
                null_rate=0.0,
                status="healthy",
            ),
        )
