"""Budget rules, bootstrap calculations and Streamlit interactions."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from core.demo_data import simulator_example
from core.response_curves import fit_channel_response_curves
from core.simulator import Channel, build_channels, check_allocation, move_budget, project, suggest_allocation

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def channels():
    return build_channels(fit_channel_response_curves(simulator_example(), bootstrap_samples=30))


def test_sliders_conserve_cents_and_stop_at_limits(channels):
    original = [15000, 10000, 20000]
    adjusted = move_budget(channels, original, 2, 34999)
    assert adjusted == [5000, 5001, 34999]
    assert original == [15000, 10000, 20000]
    assert move_budget(channels, adjusted, 2, 40000) == [5000, 5000, 35000]
    limited = [replace(channels[0], minimum=14000), *channels[1:]]
    assert move_budget(limited, original, 2, 35000) == [14000, 5000, 26000]


@pytest.mark.parametrize("amounts", [
    [15000, 10000], [15000, 10000, 20001], [4999, 10000, 30001],
    [15000.5, 9999.5, 20000], [15000, 15001, 14999],
])
def test_reject_invalid_allocations(channels, amounts):
    with pytest.raises(ValueError):
        project(channels, amounts)


def test_optimizer_improves_example_and_honors_caps(channels):
    current = [c.current for c in channels]
    suggestion = suggest_allocation(channels)
    check_allocation(channels, suggestion)
    assert suggestion[1] == channels[1].maximum
    before = project(channels, current)
    after = project(channels, suggestion)
    assert after["conversions"][0] > before["conversions"][0]
    assert after["cpa"][0] < before["cpa"][0]
    assert after["conversions"][1] < after["conversions"][2]


def test_optimizer_matches_exhaustive_cent_search(channels):
    pair = [replace(c, minimum=9000, maximum=11000, current=10000, coefficient=a)
            for c, a in zip(channels, [3.04, 3.0])]
    outcomes = [project(pair, [x, 20000 - x])["conversions"][0] for x in range(9000, 11001)]
    assert suggest_allocation(pair)[0] == 9000 + np.argmax(outcomes)


def test_failed_solver_never_returns_a_partial_suggestion(channels, monkeypatch):
    monkeypatch.setattr("core.simulator.minimize", lambda *args, **kwargs: SimpleNamespace(success=False))
    with pytest.raises(ValueError, match="No reliable suggestion"):
        suggest_allocation(channels)


def test_portfolio_range_uses_draw_totals_and_inverse_cpa():
    # The two bootstrap series offset one another. Adding channel
    # percentiles would invent variation that the paired totals don't have.
    pair = [Channel("A", 100, 50, 180, 2, (1, 2, 3), 0, ""),
            Channel("B", 100, 50, 180, 2, (3, 2, 1), 0, "")]
    result = project(pair, [100, 100])
    assert result["conversions"] == pytest.approx([4 * np.log(2)] * 3)
    assert result["cpa"] == pytest.approx([2 / (4 * np.log(2))] * 3)
    result = project(pair, [150, 50])
    totals = np.array([1, 2, 3]) * np.log(2.5) + np.array([3, 2, 1]) * np.log(1.5)
    assert result["cpa"][1:] == pytest.approx(np.percentile(2 / totals, [10, 90]))


def test_no_division_by_zero(channels):
    empty = replace(channels[0], minimum=0, current=0)
    assert project([empty], [0])["cpa"] is None


@pytest.mark.parametrize("demo", ["bakery", "nonprofit"])
def test_original_demos_do_not_force_a_transfer(demo, channels):
    data = pd.read_csv(ROOT / "data" / "demo" / demo / "demo_campaigns.csv")
    demo_channels = build_channels(fit_channel_response_curves(data, bootstrap_samples=20))
    assert [c.name for c in demo_channels if not c.reason] == ["Google Search"]
    assert suggest_allocation(demo_channels) == [c.current for c in demo_channels]
    held = [c for c in demo_channels if c.reason]
    mixed = channels + held
    proposed = suggest_allocation(mixed)
    assert proposed[len(channels):] == [c.current for c in held]
    conversions = project(mixed, proposed)["conversions"][0]
    base = project(channels, proposed[:len(channels)])["conversions"][0]
    assert conversions == pytest.approx(base + sum(c.fixed_conversions for c in held))


def test_no_bootstraps_prevents_suggestions():
    fits = fit_channel_response_curves(simulator_example(), bootstrap_samples=0)
    locked = build_channels(fits)
    assert all(c.reason for c in locked)
    with pytest.raises(ValueError, match="too few"):
        project(locked, [c.current for c in locked])


def test_simulator_interactions():
    app = AppTest.from_file(str(ROOT / "app" / "Home.py"), default_timeout=30).run()
    assert not app.exception and not app.slider
    assert any("Keep the current split" in note.value for note in app.info)
    app.toggle[0].set_value(True).run()
    assert not app.exception
    assert any("Modeled Scenario" in note.value and "Cause and effect" in note.value
               for note in app.warning)
    assert sum("80% range" in note.value for note in app.caption) == 4
    original = [slider.value for slider in app.slider]
    assert original == [150, 100, 200]
    app.slider[1].set_value(125.37).run()
    assert [s.value for s in app.slider] == [124.63, 125.37, 200]
    app.button[0].click().run()
    assert sum(round(s.value * 100) for s in app.slider) == 45000
    assert app.slider[1].value == 150
    app.button[1].click().run()
    assert [s.value for s in app.slider] == original
    app.radio[0].set_value(app.radio[0].options[1]).run()
    assert not app.exception and not app.slider
