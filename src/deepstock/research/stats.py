"""Statistics for research evidence: robust means, OLS/HAC, multiple testing, DSR, power.

Only numpy and the standard library are used, so the kit adds no dependency.
p-values use the normal approximation, which is adequate for the sample sizes
the kit accepts (``MIN_OBSERVATIONS``); smaller samples are refused.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from statistics import NormalDist

import numpy as np

NORMAL = NormalDist()
MIN_OBSERVATIONS = 30
EULER_GAMMA = 0.5772156649015329


def two_sided_p(t_stat: float) -> float:
    if not math.isfinite(t_stat):
        return float("nan")
    return 2.0 * (1.0 - NORMAL.cdf(abs(t_stat)))


@dataclass(frozen=True)
class MeanTest:
    n: int
    clusters: int
    mean: float
    se: float
    t: float
    p: float


def clustered_mean(values, clusters=None) -> MeanTest:
    """Mean with cluster-robust standard error (clusters default to observations).

    Uses the CR1 small-sample factor G/(G-1). Events that share a decision date
    are one cluster, so cross-sectional correlation on busy days is not treated
    as independent evidence.
    """
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or not np.isfinite(x).all():
        raise ValueError("Finite one-dimensional values required")
    n = len(x)
    if n < MIN_OBSERVATIONS:
        raise ValueError(f"At least {MIN_OBSERVATIONS} observations required, got {n}")
    groups = np.arange(n) if clusters is None else np.asarray(clusters)
    if len(groups) != n:
        raise ValueError("Cluster labels must align with values")
    mean = float(x.mean())
    resid = x - mean
    _, inverse = np.unique(groups, return_inverse=True)
    sums = np.bincount(inverse, weights=resid)
    g = len(sums)
    if g < 2:
        raise ValueError("At least two clusters required")
    variance = float((sums ** 2).sum()) / n ** 2 * g / (g - 1)
    se = math.sqrt(variance)
    t = mean / se if se > 0 else float("nan")
    return MeanTest(n, g, mean, se, t, two_sided_p(t))


@dataclass(frozen=True)
class OlsResult:
    coef: np.ndarray
    se: np.ndarray
    t: np.ndarray
    p: np.ndarray
    n: int
    names: tuple[str, ...]

    def get(self, name: str) -> dict:
        i = self.names.index(name)
        return {"coef": float(self.coef[i]), "se": float(self.se[i]), "t": float(self.t[i]), "p": float(self.p[i])}


def ols(y, X, names=None, *, hac_lags: int | None = None, clusters=None, add_constant: bool = True) -> OlsResult:
    """OLS with Newey-West (Bartlett) HAC or cluster-robust errors; plain White otherwise."""
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    if add_constant:
        X = np.column_stack([np.ones(len(y)), X])
        names = ("const", *(names or [f"x{i}" for i in range(X.shape[1] - 1)]))
    else:
        names = tuple(names or [f"x{i}" for i in range(X.shape[1])])
    if len(y) != len(X) or not (np.isfinite(y).all() and np.isfinite(X).all()):
        raise ValueError("Aligned finite y and X required")
    n, k = X.shape
    if n < max(MIN_OBSERVATIONS, k + 2):
        raise ValueError("Too few observations for regression")
    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ X.T @ y
    u = y - X @ beta
    scores = X * u[:, None]
    if clusters is not None:
        _, inverse = np.unique(np.asarray(clusters), return_inverse=True)
        g = inverse.max() + 1
        summed = np.zeros((g, k))
        np.add.at(summed, inverse, scores)
        meat = summed.T @ summed * (g / (g - 1)) * ((n - 1) / (n - k))
    else:
        meat = scores.T @ scores
        if hac_lags:
            for lag in range(1, hac_lags + 1):
                weight = 1.0 - lag / (hac_lags + 1.0)
                gamma = scores[lag:].T @ scores[:-lag]
                meat += weight * (gamma + gamma.T)
        meat *= n / (n - k)
    cov = xtx_inv @ meat @ xtx_inv
    se = np.sqrt(np.diag(cov))
    t = beta / se
    p = np.array([two_sided_p(v) for v in t])
    return OlsResult(beta, se, t, p, n, tuple(names))


def newey_west_lags(n: int) -> int:
    """Rule-of-thumb lag length floor(4 (n/100)^(2/9))."""
    return int(math.floor(4 * (n / 100.0) ** (2.0 / 9.0)))


def holm(pvalues) -> list[float]:
    """Holm step-down adjusted p-values (family-wise error control)."""
    p = [float(v) for v in pvalues]
    order = sorted(range(len(p)), key=lambda i: p[i])
    adjusted = [0.0] * len(p)
    running = 0.0
    m = len(p)
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        adjusted[i] = running
    return adjusted


def benjamini_hochberg(pvalues) -> list[float]:
    """Benjamini-Hochberg adjusted q-values (false discovery rate control)."""
    p = [float(v) for v in pvalues]
    m = len(p)
    order = sorted(range(m), key=lambda i: p[i], reverse=True)
    adjusted = [0.0] * m
    running = 1.0
    for position, i in enumerate(order):
        rank = m - position
        running = min(running, p[i] * m / rank)
        adjusted[i] = min(1.0, running)
    return adjusted


def expected_max_sharpe(n_trials: int, sharpe_variance: float) -> float:
    """Expected maximum Sharpe of ``n_trials`` skill-less trials (Bailey and Lopez de Prado)."""
    if n_trials < 1 or sharpe_variance < 0:
        raise ValueError("Positive trial count and non-negative variance required")
    if n_trials == 1:
        return 0.0
    a = NORMAL.inv_cdf(1.0 - 1.0 / n_trials)
    b = NORMAL.inv_cdf(1.0 - 1.0 / (n_trials * math.e))
    return math.sqrt(sharpe_variance) * ((1.0 - EULER_GAMMA) * a + EULER_GAMMA * b)


def deflated_sharpe(sharpe: float, n_obs: int, n_trials: int, sharpe_variance: float,
                    skew: float = 0.0, kurtosis: float = 3.0) -> dict:
    """Deflated Sharpe ratio for per-period (not annualised) Sharpe estimates.

    ``n_trials`` must come from the trial ledger, and ``sharpe_variance`` is the
    variance of the per-period Sharpe ratios across those trials.
    """
    if n_obs < MIN_OBSERVATIONS:
        raise ValueError("Too few observations for a deflated Sharpe")
    benchmark = expected_max_sharpe(n_trials, sharpe_variance)
    denominator = 1.0 - skew * sharpe + (kurtosis - 1.0) / 4.0 * sharpe ** 2
    if denominator <= 0:
        raise ValueError("Non-positive Sharpe variance term")
    z = (sharpe - benchmark) * math.sqrt(n_obs - 1) / math.sqrt(denominator)
    return {"sharpe": sharpe, "benchmark_sharpe": benchmark, "z": z, "probability": NORMAL.cdf(z),
            "n_obs": n_obs, "n_trials": n_trials}


def minimum_detectable_effect(sd: float, n: int, t_hurdle: float = 3.0, design_effect: float = 1.0) -> float:
    """Smallest mean detectable at ``t_hurdle`` given dispersion, count and clustering design effect."""
    if n <= 0 or sd < 0 or design_effect <= 0:
        raise ValueError("Positive count and design effect required")
    return t_hurdle * sd * math.sqrt(design_effect) / math.sqrt(n)


def sign_share(values_by_fold: dict, direction: int = 1) -> float:
    """Share of folds whose mean has the predicted sign (folds with no data are excluded)."""
    means = [float(np.mean(v)) for v in values_by_fold.values() if len(v)]
    if not means:
        raise ValueError("No folds with data")
    return sum(direction * m > 0 for m in means) / len(means)


def trimmed_mean_test(values, clusters=None, *, direction: int = 1, top_share: float = 0.01) -> MeanTest:
    """Re-test after removing the top ``top_share`` most favourable observations.

    Guards against a result carried by a handful of events.
    """
    x = np.asarray(values, dtype=float)
    k = int(math.ceil(len(x) * top_share))
    order = np.argsort(direction * x)
    keep = np.sort(order[: len(x) - k]) if k else np.arange(len(x))
    groups = None if clusters is None else np.asarray(clusters)[keep]
    return clustered_mean(x[keep], groups)
