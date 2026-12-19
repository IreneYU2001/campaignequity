# Model Notes — Response Curves & Audience Gap (Week 3)

## Honesty guardrail

Every simulated or predicted figure in CampaignEquity is a **Modeled
Scenario**: an estimate from past patterns in the user's own data, shown
with a range, never as a proven causal effect. Only the Prove It Test
Planner (Week 5) can move a recommendation from "modeled" to
"confirmed", and only after the user uploads results from a real test.

## Diminishing-returns response curves (`core/response_curves.py`)

- Campaigns are summed to one spend/conversions row per channel per
  reporting date.
- For each channel we fit `conversions = a * log1p(spend)` with SciPy
  `curve_fit` (a ≥ 0). The log form is concave by construction: each
  additional dollar buys fewer conversions than the previous one. This
  is a deliberate simplification of the saturation curves used in
  marketing mix modeling (Meta Robyn, Google Meridian) — appropriate
  for a few hundred dollars a month and weekly data, not a substitute
  for full MMM.
- Uncertainty: reporting periods are bootstrapped (resampled with
  replacement, 200 refits, fixed seed for reproducibility). The app
  shows the middle 80% (10th–90th percentile) of predicted conversions
  at the channel's average period spend, never a single number alone.
- The summary table also reports marginal conversions per next $100 at
  average spend (the curve's derivative) and R². A low or negative R²
  means spend alone explains little; the UI says to trust that curve
  less.
- A channel is **not modeled**, with a plain-English reason shown, when
  it has fewer than 8 reporting periods, when spend barely varies
  (coefficient of variation < 0.05), or when it has no conversions.
  Channels are reported, never silently dropped.

### Limitations

- Platform-reported conversions are taken at face value; overlapping
  attribution across platforms can inflate several channels at once.
- Seasonality, promotions, price changes, and offline activity are not
  controlled for. A curve can look strong because spend and demand both
  rise in December.
- Offline expenses (flyers, radio) are not in the curve fit; they enter
  the scorecard and the attribution gap. Channels with mostly offline
  spend will be under-modeled until expenses carry conversion counts.
- Extrapolation beyond observed spend is shown only to 125% of the
  maximum observed period spend and should be read as a scenario.

## Audience Gap Finder (`core/audience_gap.py`)

- Survey "How did you hear about us?" shares are compared with spend
  shares (campaigns + offline expenses), matched case-insensitively by
  channel/source name.
- The **attribution gap** is the share of survey responses naming a
  source with no matching spend channel (typically word of mouth).
  It is demand the ad dashboards cannot see, not proof that the source
  caused the visit.
- Segment breakdowns (language, age band, ZIP) show response count,
  share, average would-return, and percent rating 4+. Segments with
  fewer than 10 responses are flagged `small_sample` in the UI.
- Survey answers are self-reported and biased toward memorable
  channels; people who never became customers are not surveyed.

## Review-driven safeguards (Gemini review of PR #3, 2026-12-18)

- **Low-signal gate.** A channel with R² < 0.10 is flagged
  `low_signal` in the app ("low — do not rank"). Week 4's simulator
  must not recommend moving budget into or out of a low-signal channel
  based on its marginal return; it holds that channel's budget and
  reallocates only among usable-signal channels. On the demo bakery,
  Google Search (R² 0.17) is usable; Facebook Ads (0.00) and Instagram
  Boost (negative) are low-signal.
- **Why not log-with-intercept or Hill?** On demo data,
  `a * log1p(spend) + b` raises Google Search R² to about 0.61 but with
  an intercept near −175 conversions, which inflates the marginal
  return at average spend to an implausible ≈15 conversions per $100
  and predicts negative conversions at low spend. Hill fits are
  similarly degenerate at this data size (saturation point orders of
  magnitude beyond observed spend). The through-origin log curve is
  the conservative choice until pilot data with wider spend variation
  exists; revisit then.
- **Bootstrap limits.** Resampling periods treats weeks as
  independent; autocorrelation and seasonality mean true uncertainty
  is wider than shown. The app therefore also ranges the marginal
  metric itself, and low-signal gating (above) is the main defense
  against over-reading tight intervals.
- **Disclosure floor.** Segment metrics with fewer than 10 responses
  are suppressed (shown as blank, flagged `suppressed`), and ZIP
  codes with fewer than 10 responses are combined into one row.
  No cross-tabulations (e.g. language × ZIP) are shown.
- **Attribution denominators.** Survey share includes word of mouth
  and other no-spend sources; the table also shows a paid-only survey
  share renormalized over responses naming a spend channel, so paid
  channels are not made to look under-attributed by construction.
  Channel/source matching is case- and whitespace-normalized exact
  matching; unmatched survey sources are listed in the table (never
  silently dropped), which is how alias mismatches (e.g. "IG" vs
  "Instagram Boost") surface for the owner to fix.
- **Input guards already in place.** Upload validation rejects
  negative, missing, or non-finite spend/conversions before modeling;
  the curve module additionally clips negatives defensively and
  reports channels with too few periods, near-flat spend, or zero
  conversions instead of fitting them.

## What Week 4 builds on this

The Budget Rescue Simulator will reuse these fitted curves to model
moving a fixed budget between channels with sliders and a constrained
optimizer, carrying the same Modeled Scenario badge and bootstrap
ranges through every output, and honoring the low-signal gate above.
