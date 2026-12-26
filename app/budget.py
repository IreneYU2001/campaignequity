"""Streamlit controls for the session's fixed-budget comparison."""

import streamlit as st

from core.demo_data import simulator_example
from core.response_curves import fit_channel_response_curves
from core.simulator import build_channels, move_budget, project, suggest_allocation


@st.cache_data(show_spinner=False)
def _practice_fits():
    # This cache only ever receives the built-in synthetic exercise.
    return fit_channel_response_curves(simulator_example())


def _show_metrics(title, result):
    st.markdown(f"**{title}**")
    for name, key, fmt in [
        ("Conversions", "conversions", "{:,.1f}"),
        ("Cost per acquisition", "cpa", "${:,.2f}"),
    ]:
        values = result[key]
        if values is None:
            st.metric(name, "N/A")
            st.caption("CPA is undefined when conversions can be zero.")
        else:
            point, low, high = map(fmt.format, values)
            st.metric(name, point)
            st.caption(f"80% range · {low} – {high}")


@st.fragment
def render_simulator(fits, source):
    st.header("Budget Rescue Simulator")
    practice = st.toggle("Use a separate synthetic practice example", key=f"practice_{source}")
    if practice:
        fits = _practice_fits()
        st.caption("Practice only · 24 synthetic weeks. This section ignores the sidebar dataset.")

    channels = build_channels(fits)
    current = [c.current for c in channels]
    active = [i for i, c in enumerate(channels) if c.minimum < c.maximum]
    st.warning(
        "**Modeled Scenario** · Estimates use past patterns in the selected data. "
        "Cause and effect have not been tested. Try a small experiment before moving money."
    )
    st.markdown(f"**Fixed campaign budget · ${sum(current) / 100:,.2f} per reporting period**")
    st.caption(
        "Based on each channel’s average spend per reporting date. "
        "Uses campaign conversions only, excluding separate transactions and offline expenses."
    )

    if len(active) < 2:
        st.info(
            "Keep the current split. At least two channels need reliable curves and room to move. "
            "Turn on the practice example above to try the controls."
        )
    for c in channels:
        if c.minimum == c.maximum or len(active) < 2:
            st.text(f"{c.name}  ·  ${c.current / 100:,.2f} held  ·  "
                    f"{c.reason or 'No other eligible channel to trade with.'}")
    if len(active) < 2:
        return

    prefix = f"budget_{source}_{practice}"
    keys = [f"{prefix}_{i}" for i in range(len(channels))]
    state = st.session_state
    for i in active:
        state.setdefault(keys[i], current[i] / 100)

    def read_amounts():
        return [round(state[k] * 100) if i in active else current[i] for i, k in enumerate(keys)]

    def apply(amounts):
        state.pop("budget_notice", None)
        for i in active:
            state[keys[i]] = amounts[i] / 100

    def rebalance(i, before):
        target = round(state[keys[i]] * 100)
        balanced = move_budget(channels, before, i, target)
        apply(balanced)
        if balanced[i] != target:
            state["budget_notice"] = "Stopped at the other channels’ available budget limits."

    def suggest():
        try:
            proposed = suggest_allocation(channels)
        except ValueError as exc:
            state["budget_notice"] = str(exc)
            return
        apply(proposed)
        if proposed == current:
            state["budget_notice"] = "The optimizer found no improvement over the current split."

    amounts = read_amounts()
    controls, results = st.columns([1.1, 1], gap="large")
    with controls:
        st.markdown("**Adjust spending**")
        st.caption(
            "Each slider stays within historical spending limits. Other channels "
            "balance the change from top to bottom."
        )
        for i in active:
            c = channels[i]
            st.slider(
                f"{c.name} · current ${c.current / 100:,.2f}",
                help=f"Allowed range: ${c.minimum / 100:,.2f} to ${c.maximum / 100:,.2f}.",
                min_value=c.minimum / 100, max_value=c.maximum / 100,
                step=0.01, format="$%.2f", key=keys[i],
                on_change=rebalance, args=(i, amounts),
            )
        with st.container(horizontal=True):
            st.button("Suggest reallocation", type="primary", on_click=suggest)
            st.button("Reset", on_click=apply, args=(current,))
        if message := state.pop("budget_notice", None):
            st.info(message)

    with results, st.container(border=True):
        st.badge("Modeled Scenario", color="orange")
        st.markdown(f"**Proposed total · ${sum(amounts) / 100:,.2f} per period**")
        before, after = st.columns(2)
        with before:
            _show_metrics("Current split", project(channels, current))
        with after:
            _show_metrics("Proposed split", project(channels, amounts))
        st.caption(
            "Ranges show the middle 80% of bootstrap estimates. Held channels "
            "keep their historical averages. Actual results may vary more."
        )
