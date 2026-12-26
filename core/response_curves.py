"""Per-channel diminishing-returns response curves (Week 3).

Fits conversions = a * log1p(spend) to each channel's period-level
spend/conversions with SciPy, and bootstraps the rows to get a range
for predicted conversions at the channel's average period spend.

Every number produced here is a modeled scenario from past patterns in
the user's own data. It is not a proven causal effect; only a Prove It
test (Week 5) can confirm a recommendation.
"""

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

MIN_PERIODS = 8
MIN_SPEND_CV = 0.05  # coefficient of variation; below this spend barely moves
BOOTSTRAP_SAMPLES = 200
# Below this R² the curve explains too little to rank channels by marginal
# return. Week 4's simulator must not base reallocation on low-signal
# channels; it falls back to holding the current split for them.
LOW_SIGNAL_R2 = 0.10
RANDOM_SEED = 20261218


def _log_response(spend: np.ndarray, a: float) -> np.ndarray:
    return a * np.log1p(spend)


def _fit_a(spend: np.ndarray, conversions: np.ndarray) -> Optional[float]:
    """Fit the single log-curve parameter; None if the fit fails."""
    if np.all(conversions <= 0) or np.all(spend <= 0):
        return None
    # Least-squares starting point for a linear-in-log1p model.
    x = np.log1p(spend)
    denom = float(np.dot(x, x))
    a0 = float(np.dot(x, conversions) / denom) if denom > 0 else 1.0
    a0 = max(a0, 1e-6)
    try:
        popt, _ = curve_fit(
            _log_response, spend, conversions, p0=[a0], bounds=(0.0, np.inf), maxfev=5000
        )
    except (RuntimeError, ValueError):
        return None
    return float(popt[0])


def aggregate_channel_periods(campaigns_df: pd.DataFrame) -> pd.DataFrame:
    """Sum campaigns to one spend/conversions row per channel per date."""
    df = campaigns_df.copy()
    # Upload validation already rejects negative/non-finite values; clip
    # defensively so direct callers cannot feed curve_fit invalid inputs.
    df["spend"] = pd.to_numeric(df["spend"], errors="coerce").fillna(0.0).clip(lower=0.0)
    df["conversions"] = (
        pd.to_numeric(df["conversions"], errors="coerce").fillna(0.0).clip(lower=0.0)
    )
    return (
        df.groupby(["channel", "date"], as_index=False)[["spend", "conversions"]]
        .sum()
        .sort_values(["channel", "date"])
    )


def fit_channel_response_curves(
    campaigns_df: pd.DataFrame,
    bootstrap_samples: int = BOOTSTRAP_SAMPLES,
    seed: int = RANDOM_SEED,
) -> List[Dict]:
    """Fit a response curve per channel.

    Returns one dict per channel with status "ok" or a plain-English
    reason the channel cannot be modeled yet (too few periods, spend
    barely varies, or no conversions). Channels that cannot be modeled
    are reported, never silently dropped.
    """
    periods = aggregate_channel_periods(campaigns_df)
    rng = np.random.default_rng(seed)
    results: List[Dict] = []

    for channel, group in periods.groupby("channel"):
        spend = group["spend"].to_numpy(dtype=float)
        conversions = group["conversions"].to_numpy(dtype=float)
        base = {
            "channel": channel,
            "n_periods": int(len(group)),
            "avg_period_spend": float(spend.mean()) if len(spend) else 0.0,
            "avg_period_conversions": float(conversions.mean()) if len(conversions) else 0.0,
            "status": "ok",
            "reason": "",
        }

        if len(group) < MIN_PERIODS:
            base.update(
                status="insufficient_data",
                reason=(
                    f"Only {len(group)} reporting periods; at least {MIN_PERIODS} "
                    "are needed before a curve means anything."
                ),
            )
            results.append(base)
            continue
        if spend.mean() <= 0 or spend.std(ddof=0) / spend.mean() < MIN_SPEND_CV:
            base.update(
                status="insufficient_variation",
                reason=(
                    "Spend barely changes from period to period, so the data "
                    "cannot show what happens when spend goes up or down."
                ),
            )
            results.append(base)
            continue
        if np.all(conversions <= 0):
            base.update(
                status="no_conversions",
                reason="No conversions recorded for this channel, so there is no response to model.",
            )
            results.append(base)
            continue

        a = _fit_a(spend, conversions)
        if a is None:
            base.update(status="fit_failed", reason="The curve could not be fit to this channel's data.")
            results.append(base)
            continue

        predicted = _log_response(spend, a)
        ss_res = float(np.sum((conversions - predicted) ** 2))
        ss_tot = float(np.sum((conversions - conversions.mean()) ** 2))
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0

        avg_spend = float(spend.mean())
        # Bootstrap rows (periods) with replacement and refit, to show a
        # range for predicted conversions at average spend instead of a
        # single precise-looking number.
        boot_coefficients = []
        boot_predictions = []
        boot_marginals = []
        n = len(group)
        for _ in range(bootstrap_samples):
            idx = rng.integers(0, n, size=n)
            a_boot = _fit_a(spend[idx], conversions[idx])
            if a_boot is not None:
                boot_coefficients.append(a_boot)
                boot_predictions.append(float(_log_response(np.array([avg_spend]), a_boot)[0]))
                boot_marginals.append(float(a_boot / (1.0 + avg_spend) * 100.0))
        if boot_predictions:
            lo, hi = np.percentile(boot_predictions, [10, 90])
            m_lo, m_hi = np.percentile(boot_marginals, [10, 90])
        else:
            lo = hi = float(_log_response(np.array([avg_spend]), a)[0])
            m_lo = m_hi = float(a / (1.0 + avg_spend) * 100.0)

        # Marginal conversions from the next $100 at average spend:
        # derivative a / (1 + spend), scaled to $100.
        marginal_per_100 = float(a / (1.0 + avg_spend) * 100.0)

        curve_spend = np.linspace(0, max(spend.max() * 1.25, avg_spend * 1.5), 50)
        base.update(
            a=a,
            r2=float(r2),
            predicted_at_avg_spend=float(_log_response(np.array([avg_spend]), a)[0]),
            predicted_range=(float(lo), float(hi)),
            marginal_conversions_per_100=marginal_per_100,
            marginal_range=(float(m_lo), float(m_hi)),
            bootstrap_fits=len(boot_predictions),
            bootstrap_a=tuple(boot_coefficients),
            low_signal=bool(r2 < LOW_SIGNAL_R2),
            observed=group[["date", "spend", "conversions"]].reset_index(drop=True),
            curve=pd.DataFrame(
                {"spend": curve_spend, "predicted_conversions": _log_response(curve_spend, a)}
            ),
        )
        results.append(base)

    return results
