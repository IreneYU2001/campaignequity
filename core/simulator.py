"""Budget Rescue Simulator. All allocations and limits are integer cents."""

from dataclasses import dataclass
from math import isfinite
from numbers import Integral

import numpy as np
from scipy.optimize import minimize

from core.response_curves import LOW_SIGNAL_R2


@dataclass(frozen=True)
class Channel:
    name: str
    current: int
    minimum: int
    maximum: int
    coefficient: float
    draws: tuple[float, ...]
    fixed_conversions: float
    reason: str


def build_channels(fits):
    """Keep unsupported channels in both the budget and the denominator."""
    channels = []
    for fit in fits:
        current = round(fit["avg_period_spend"] * 100)
        reason = fit["reason"]
        if fit["status"] == "ok":
            if not isfinite(fit["r2"]) or fit["r2"] < LOW_SIGNAL_R2:
                reason = "Spend explains too little of the variation in conversions."
            elif len(fit["bootstrap_a"]) < 2:
                reason = "Too few successful bootstrap fits to show a range."
        if reason or fit["status"] != "ok":
            channels.append(Channel(fit["channel"], current, current, current, 0, (),
                                    fit["avg_period_conversions"], reason or "No fit available."))
        else:
            spend = fit["observed"]["spend"]
            channels.append(Channel(fit["channel"], current, round(spend.min() * 100),
                                    round(spend.max() * 100), fit["a"], fit["bootstrap_a"], 0, ""))
    return channels


def check_allocation(channels, amounts):
    if len(amounts) != len(channels) or any(
        not isinstance(x, Integral) or not 0 <= c.minimum <= x <= c.maximum
        or not c.minimum <= c.current <= c.maximum
        for c, x in zip(channels, amounts)
    ):
        raise ValueError("Use whole cents within each channel's limits.")
    if sum(amounts) != sum(c.current for c in channels):
        raise ValueError("The total budget must stay fixed.")


def move_budget(channels, amounts, index, target):
    """Offset a slider edit in display order, stopping at available capacity."""
    check_allocation(channels, amounts)
    if not isinstance(target, Integral):
        raise ValueError("Use whole cents for the target.")
    result = list(amounts)
    channel = channels[index]
    remaining = min(channel.maximum, max(channel.minimum, target)) - amounts[index]
    for i, other in enumerate(channels):
        if i == index:
            continue
        offset = min(result[i] - other.minimum, max(result[i] - other.maximum, remaining))
        result[i] -= offset
        result[index] += offset
        remaining -= offset
    check_allocation(channels, result)
    return result


def suggest_allocation(channels):
    """Maximize fitted conversions at fixed spend using bounded SLSQP."""
    current = [c.current for c in channels]
    check_allocation(channels, current)
    active = [i for i, c in enumerate(channels) if c.minimum < c.maximum]
    if len(active) < 2:
        return current
    curves = [channels[i] for i in active]
    a = np.array([c.coefficient for c in curves])
    start = np.array([c.current for c in curves]) / 100
    bounds = [(c.minimum / 100, c.maximum / 100) for c in curves]

    def objective(x):
        return -float(a @ np.log1p(x))

    fit = minimize(
        objective, start, jac=lambda x: -a / (1 + x), method="SLSQP",
        bounds=bounds, constraints={"type": "eq", "fun": lambda x: x.sum() - start.sum()},
        options={"ftol": 1e-10, "maxiter": 300},
    )
    if (not fit.success or not np.isfinite(fit.x).all()
            or abs(fit.x.sum() - start.sum()) > 1e-5):
        raise ValueError("No reliable suggestion. Try adjusting the sliders manually.")

    # Floor to cents, then give each remaining cent to the best feasible gain.
    result = current.copy()
    for i, x in zip(active, fit.x):
        c = channels[i]
        result[i] = min(c.maximum, max(c.minimum, int(np.floor(x * 100))))
    residual = sum(current) - sum(result)
    if not 0 <= residual <= len(active):
        raise ValueError("Could not balance the suggestion to the cent.")
    for _ in range(residual):
        candidates = [i for i in active if result[i] < channels[i].maximum]
        best = max(candidates, key=lambda i: channels[i].coefficient * np.log1p(1 / (100 + result[i])))
        result[best] += 1
    check_allocation(channels, result)
    if objective(np.array(result)[active] / 100) >= objective(start) - 1e-10:
        return current
    return result


def project(channels, amounts):
    """Return point and middle 80% of joint draws for each scenario metric."""
    check_allocation(channels, amounts)
    count = min((len(c.draws) for c in channels if not c.reason), default=0)
    if count < 2:
        raise ValueError("There are too few fitted channels to show a range.")
    totals = np.zeros(count + 1)
    for channel, amount in zip(channels, amounts):
        if channel.reason:
            totals += channel.fixed_conversions
        else:
            coefficients = np.array((channel.coefficient, *channel.draws[:count]))
            totals += coefficients * np.log1p(amount / 100)

    def interval(values):
        low, high = np.percentile(values[1:], [10, 90])
        return float(values[0]), float(low), float(high)

    cpa = interval(sum(amounts) / 100 / totals) if np.all(totals > 0) else None
    return {"conversions": interval(totals), "cpa": cpa}
