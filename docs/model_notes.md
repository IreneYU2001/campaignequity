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

## What Week 4 builds on this

The Budget Rescue Simulator will reuse these fitted curves to model
moving a fixed budget between channels with sliders and a constrained
optimizer, carrying the same Modeled Scenario badge and bootstrap
ranges through every output.
