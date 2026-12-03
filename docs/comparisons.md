# Comparisons

Choose `predictive` to compare a single retrieval’s prior and posterior thermal
depth distributions, `compare-ag` to compare conditional geometric albedos, or
`compare-eclipse-predictions` to compare eclipse predictions and optional observed
depths grouped by the datasets used in retrievals.

## Prior and posterior thermal predictions

`predictive` shows how a single retrieval changes the predicted thermal eclipse
depth distribution relative to its priors. It draws parameter samples from the
saved priors and evaluates those samples and the saved weighted posterior through
the same forward model, without rerunning the retrieval sampler. The initial
calculation therefore needs the model dependencies and physical inputs used by
the run; plotting saved predictions does not need the forward model.

```bash
python -m taurex_analysis predictive \
  runs/HD149026b/blackbody_IRAC2/run01 \
  --bands TESS CHEOPS --prior-draws 5000 --seed 0 \
  --label "Blackbody: IRAC-2" \
  --output analyses/HD149026b/predictive_blackbody_IRAC2

python -m taurex_analysis predictive \
  --output analyses/HD149026b/predictive_blackbody_IRAC2 \
  --replot --bins 80 --log-depth
```

Pass the retrieval run directory containing `posterior.npz`, rather than its
postprocessed `analysis/` subdirectory. `--bands` selects responses available to
the saved model (default: TESS and CHEOPS). `--prior-draws` controls the number of
prior samples (default: 5000), `--seed` makes those draws reproducible, and
`--label` sets the figure title. These options are supplied on the command line;
there is no separate predictive plot JSON.

The figure places bands side by side, with thermal depth in ppm on the x-axis
and probability density on the y-axis. Gray filled histograms show the prior;
blue outlines show the weighted posterior. Points and bars below each panel
mark medians and 68% intervals. On a linear axis, a much narrower posterior gets
a zoomed inset. `--bins` sets the histogram resolution (default: 60), while
`--log-depth` uses logarithmic bins and a logarithmic depth axis, requiring
strictly positive predictions. Densities remain per ppm. `--replot` reloads saved
predictions so these display options can be changed without model evaluations.

Outputs include `predictive_comparison.png` and `.pdf`,
`predictive_intervals.csv` (median, 68%, and 99.7% equal-tailed intervals), and
`predictive_samples.npz` (parameters, depths, and posterior weights).
`predictive_provenance.json` records inputs, settings, and failed evaluations;
checkpoint files and `predictive_identity.json` support resuming the same
calculation. Use an output directory separate from the run, and a new directory
when changing the calculation's inputs or settings. These are thermal-depth
distributions without added measurement noise. When evaluations fail, summaries
are conditional on valid evaluations; the provenance reports rejected prior
counts and posterior weight.

## Conditional geometric albedo comparison

`compare-ag` converts observed eclipse constraints into geometric albedos for each
retrieval dataset and model. It replaces `compare-optical`; eclipse-depth panels
now belong to `compare-eclipse-predictions`. The old command, its thermal-only
mode, and historical comparison/refresh entry points have been removed.

Both commands read the same `--config` dataset/model/band selections and optional
`--plot-config` model labels, colors, and layout. No retrieval or forward-model
rerun is needed. Any saved band can be selected.

```bash
python -m taurex_analysis compare-ag \
  --config planets/HD149026b/inputs/eclipse_prediction_comparison.json \
  --plot-config planets/HD149026b/plots/eclipse_prediction_comparison.json \
  --constraints planets/HD149026b/inputs/optical_constraints.csv \
  --geometry planets/HD149026b/inputs/optical_geometry.json \
  --assume-thermal-only \
  --output analyses/HD149026b/ag_comparison
```

The shared input JSON can also specify:

```json
{
  "observational_constraints": "optical_constraints.csv",
  "geometry": "optical_geometry.json",
  "prediction_component": "thermal"
}
```

Add these keys alongside `bands`, `datasets`, and optional `references`.
Paths resolve relative to the input JSON. CLI `--constraints` and `--geometry`
override the corresponding paths. `prediction_component: "thermal"` explicitly
asserts that predictions exclude reflected light; alternatively pass
`--assume-thermal-only`. A declared nonthermal component is rejected even with
the flag. The albedo command requires constraints and valid geometry for every
selected band. The eclipse plotting command can show bands without observations.

### Observed constraints

The constraints CSV supplies one observation per band, represented by a Gaussian
`measurement`, explicit `interval` rows, `upper_limit` rows, or
`hpd_upper_endpoint` rows. Gaussian measurements use `depth_ppm` and `sigma_ppm`;
explicit intervals use a best `depth_ppm`, signed `delta_lower_ppm` and
`delta_upper_ppm` offsets, and `probability`. Bounds use `depth_ppm` and
`probability`. `label`, `reference`, and `interval_type` describe the source and
interval meaning. Multiple coverage levels must describe the same observation.
The supplied HD149026b CSV demonstrates TESS intervals and a CHEOPS HPD upper
endpoint; HPD enclosed probability is not a percentile or a one-sided limit.
Only bands selected in the comparison are displayed.

The geometry JSON supplies `rp_over_a` directly, or `radius_ratio.value` and
`a_over_rstar.value`. Geometry may be shared at the top level or specified per
band under `bands`. The conversion is
`Ag = (observed_ppm - thermal_median_ppm) * 1e-6 / (Rp/a)^2`, assuming a full-phase
circular orbit. It uses fixed geometry and the median thermal prediction:
these are conditional constraints, not albedo posteriors marginalized over
thermal and geometry uncertainty. Negative inferred values are retained.

Albedo figures have geometric albedo on the x-axis and retrievals grouped by
dataset on the y-axis. Intervals retain supplied coverage and asymmetry. HPD upper
endpoints and one-sided limits use left-pointing markers: open for 68% coverage
(including Gaussian 1σ coverage up to 68.3%), filled for higher coverage such as
99.7%. The legend uses the same fill styles and retains the distinction between
HPD upper endpoints and one-sided limits.
Faint bars around endpoint markers show sensitivity to thermal p16–p84, not
an additional marginalized credible interval.

Shared style keys include `models`, `width`, `height`, `dpi`, `group_gap`,
`legend_columns`, and `combine_bands`. Albedo-specific `ag_xlim` maps band names
to `[minimum, maximum]`, and `ag_title` sets the title. Eclipse `xlim`, `title`,
reference shading, and posterior display settings are ignored by `compare-ag`.

Outputs are `ag_comparison_BAND.png`/`.pdf`, or
`ag_comparison_combined.png`/`.pdf` with `combine_bands: true`, plus
`albedo_constraints.csv`, `albedo_constraints.md`, and `provenance.json`.
Tables include dataset/model identifiers, observation semantics, thermal
summaries, geometry, and endpoint sensitivity. Provenance records the thermal-only
assumption and hashes of observation, geometry, prediction, config, and code inputs.

## Grouped eclipse predictions

These comparisons display the eclipse depths saved by each model. Their physical
content depends on the model assumptions; the current HD149026b results contain
thermal emission. The plotting and statistics workflows do not add or separate
thermal and reflected components.

`compare-eclipse-predictions` renders one PNG and PDF per band, with predicted eclipse depth
in ppm on the x-axis and retrievals grouped by dataset on the y-axis. Dots mark
medians; thick and thin horizontal lines show equal-tailed 68% and 99.7%
credible intervals. Add `--constraints CONSTRAINTS.csv` or the shared input
`observational_constraints` path to overlay measured eclipse depths. Omit both
for predictions alone. Observations use purple shading and dash-dot best-value
or endpoint lines, distinct from gray model reference shading. Their labels
preserve interval coverage and HPD/upper-limit semantics; HPD upper endpoints
are not drawn as one-sided limits. Override the color with `observation_color`.

Observed overlays work in interval, posterior ridge, and posterior overlay
layouts, with separate or combined bands. Automatic axis limits include observed
endpoints (including negative bounds); explicit `xlim` takes precedence.
Gaussian measurements show 1σ, 2σ, and 3σ central intervals. Explicit intervals
are plotted as supplied, without reconstructing observational density curves.
The provenance records the selected observations and hashes the constraints CSV.

```bash
PYTHONPATH=src python -m taurex_analysis compare-eclipse-predictions \
  --config planets/HD149026b/inputs/eclipse_prediction_comparison.json \
  --plot-config planets/HD149026b/plots/eclipse_prediction_comparison.json \
  --output analyses/HD149026b/eclipse_prediction_comparison
```

The input JSON defines `bands`, ordered `datasets`, and optional `references`.
Each dataset has a unique `name` and an ordered `models` list. Each model entry
contains a `model` ID and `results` directory containing `band_predictions.csv`.
Paths resolve relative to the input JSON, independent of the working directory.
Reuse a model ID across datasets to reuse its color and legend label. Different
datasets can contain different model lists.

`references` maps band names to objects such as
`{"dataset": "NIRCam", "model": "blackbody", "label": "Reference"}`.
The selected prediction supplies the full-height shaded intervals and dashed
median. Alternatively, supply explicit `p0_15_ppm`, `p16_ppm`, `median_ppm`,
`p84_ppm`, and `p99_85_ppm` values in the reference object. Omit a band's reference
to plot it without shading. References can differ between bands.

The optional plot JSON maps model IDs under `models` to `label` and `color`.
It also supports `width`, `height` (inches), `dpi`, `group_gap`, `legend_columns`,
`combine_bands`, `title`, `reference_color`, `reference_alpha_68`, `reference_alpha_997`, and
`xlim` (a mapping from band names to `[minimum, maximum]` in ppm).

The HD149026b example uses all fifteen available runs across five datasets and
three model families. Its reference is the variable T–P/metallicity/C/O Guillot
retrieval constrained by NIRCam plus IRAC3/4 and IRS16; change this selection as
needed. The available saved bands are CHEOPS and TESS. Kepler is a distinct
bandpass: first generate predictions with its response, then select its exact
saved band name in `bands`. Any saved band name is supported. Missing bands or
missing 99.7% endpoints raise errors; intervals are never inferred from 68%
errors. Separate figures are named `eclipse_predictions_BAND.png` and `eclipse_predictions_BAND.pdf`.
The command also saves `eclipse_predictions.csv` and input hashes with the
resolved reference intervals in `provenance.json`.

Set `"combine_bands": true` in the plot JSON to save `eclipse_predictions_combined.png` and
`eclipse_predictions_combined.pdf`, with one panel per band arranged side by side, shared
dataset rows, independent x-axes and references, and a common legend below.
The default `false` saves separate figures. `width` is the width per panel in
inches, while `height` is the overall figure height. Both layouts hide the left
y-axis spine and ticks while retaining dataset labels. Existing output files
from other layouts are left in place.

### Full posterior distributions

Use the same input configuration and command, and set these options in the
**plot** JSON to replace interval bars with filled posterior density curves:

```json
{
  "display": "posterior",
  "combine_bands": true,
  "posterior_range": "credible",
  "kde_bandwidth": 1.0,
  "kde_points": 512
}
```

Add these keys alongside your existing model colors and layout settings.
`display` defaults to `"intervals"`; `"posterior"` draws a separate ridge for each
model within each dataset group. Both display modes support separate band figures or a
combined figure, per-band x limits, and the same colors. In the ridge layout,
the reference remains a median line with 68%/99.7% shading. The overlay layout
below instead uses a dashed posterior envelope.

Posterior mode reads `band_posterior.npz` from each configured results folder,
using its `bands`, `depths_ppm`, and matching `weights` arrays. These are produced
by postprocessing alongside `band_predictions.csv`. If the file is absent,
regenerate postprocessing from the saved retrieval; percentile endpoints cannot
reconstruct a posterior distribution. The saved CSV is still used for references
and the consolidated interval export. Use files from the same postprocessing run.
If postprocessing used a finite `posterior_draws` setting, the curves represent
those saved resampled draws; use `posterior_draws: 0` when postprocessing to
retain all positive-weight posterior samples.

Each curve is a weighted Gaussian kernel density estimate (KDE), using Scott's
bandwidth multiplied by `kde_bandwidth`. Values below 1 show finer structure;
values above 1 smooth more strongly. A reflected kernel at zero keeps the plotted
support nonnegative. All positive-weight samples enter the estimate, including
the tails; no Gaussian distribution is inferred from the credible intervals.
The finite plotting grid spans the sample range plus four kernel standard
deviations and includes extra weighted sample-quantile locations to resolve narrow peaks.
`kde_points` controls the base grid resolution (integer, at least 64).

By default, `posterior_range: "credible"` zooms each panel to the envelope of all
configured 99.7% intervals (including its reference) and observed constraints, with padding. This prevents
very distant, negligible-weight samples from hiding the main distributions.
Every sample still enters the KDE; tails beyond the displayed limits are outside
the view. Set `posterior_range: "full"` to show the full KDE grid, or use `xlim`
for explicit per-band limits, which take precedence over the automatic range.

For readability, **each curve is scaled to unit peak height**. Heights show
relative density within a curve, not comparable absolute probability densities
across models; the x-axis width still shows the spread in ppm. The y-axis remains
a dataset/model layout, not a density scale. A posterior whose saved depths are
all identical is shown as a vertical point-mass marker rather than assigned an
artificial width. KDE smoothing is a visualization choice and does not alter the
saved quantiles or reference intervals.

Figures are named `eclipse_predictions_BAND_posterior.png`/`.pdf` or
`eclipse_predictions_combined_posterior.png`/`.pdf`. Interval figures retain their original
names. The command still writes `eclipse_predictions.csv` and `provenance.json`;
the latter records the display mode, KDE method, configured settings, and hashes
of the posterior files. Use separate output directories to retain provenance
for both display modes.

### Overlaying posterior distributions

Set `"display": "posterior"` and `"posterior_layout": "overlay"` in the plot JSON
to overlay models within one panel per dataset. Dataset panels are stacked in
input order, with a shared x-axis range for each band. `combine_bands: true`
arranges dataset rows and band columns in one figure; `false` produces a separate
figure per band, each containing all dataset panels. The
alternative `"posterior_layout": "ridges"` retains one row per model within each
dataset; it is the default when the setting is omitted. The supplied HD149026b
plot configuration selects overlay for posterior mode.

Overlays use model colors, explained in the legend below; each panel's label
identifies its dataset, so no dataset line styles are needed. Ordinary curves
are unfilled to keep overlapping distributions visible. The selected reference
is repeated in every dataset panel as a dashed gray KDE outline with light gray
fill, rather than a vertical interval band. In its own dataset panel it is drawn
only once, as the reference. Its `reference_color` remains configurable.
`width` is the panel-column width; `height` controls the entire figure height,
which by default grows with the number of dataset rows.
An overlay reference must select a configured `dataset` and `model`; explicit
percentiles alone cannot define its posterior envelope. Omit `references` if no
reference is wanted. Explicit percentile references remain supported in interval
and ridge layouts.

The y-axis is relative density, with each curve (including the reference) scaled
to a peak of one; areas are not equal after this display scaling. The saved
weights enter `scipy.stats.gaussian_kde` directly after normalization, affecting
both the kernel mixture and the Scott bandwidth through the effective sample
size. Zero-weight samples are omitted. If the saved draws were already resampled,
their saved equal weights are used. Peak scaling is applied only after the
weighted density is calculated. Both posterior layouts use the same KDE helper,
reflection at zero, bandwidth options, and displayed-range options.

Overlay files have the suffix `_posterior_overlay.png`/`.pdf`, for example
`eclipse_predictions_combined_posterior_overlay.png`. No retrieval or postprocessing rerun is
required when the configured folders already contain `band_posterior.npz`.

## Quantifying eclipse prediction differences

`compare-eclipse-predictions-stats` reuses the eclipse prediction comparison's dataset/model/band and
reference selections. It computes statistics directly from `band_posterior.npz`
with its saved weights; KDE smoothing, peak scaling, and displayed x limits do
not affect any metric. It does not rerun retrievals or postprocessing. Every
selected band requires a reference specified by configured `dataset` and `model`,
not explicit percentile values. Medians are recomputed from the samples with the
same weighted-quantile convention used to produce `band_predictions.csv`.

```bash
python -m taurex_analysis compare-eclipse-predictions-stats \
  --config planets/HD149026b/inputs/eclipse_prediction_comparison.json \
  --plot-config planets/HD149026b/plots/eclipse_prediction_comparison.json \
  --output analyses/HD149026b/eclipse_prediction_comparison/statistics
```

For each dataset/model/band, the exported quantities are:

| Column | Definition | Units |
|---|---|---|
| `delta_median_ppm` | Model weighted median minus reference weighted median | ppm |
| `standardized_offset` | Median difference divided by `sqrt(std_model² + std_reference²)` | Dimensionless |
| `wasserstein_ppm` | First Wasserstein distance between the two weighted empirical posterior distributions | ppm |
| `r_obs` | Wasserstein distance divided by the adopted observational scale | Dimensionless |

Weights are normalized to sum to one. The posterior standard deviation is
`sqrt(sum(w * (depth - weighted_mean)²))`, with no sample-count correction. It
measures posterior spread, not the sampling error of the median. The signed
standardized offset is descriptive, **not a calibrated significance or a p-value**:
retrievals may share observations, and the saved marginal posteriors do not
provide their joint covariance. The median offset is a difference of medians,
not necessarily the median of a distribution of differences.

Wasserstein-1 compares full distributions, including differences in width and
shape even when medians coincide. It uses all positive-weight samples, without
KDE or tail truncation. The implementation uses SciPy's weighted
`wasserstein_distance`. The reference compared with itself has zero distance.

### Observational normalization

The input JSON may specify:

```json
{
  "observational_constraints": "optical_constraints.csv"
}
```

Use the shared top-level `observational_constraints` key. Its path resolves
relative to the input JSON. `--constraints PATH` overrides it with a command-line
path. For each band, the normalization rule is:

1. Use half the width of the **68% HPD interval**: `(upper - lower) / 2`.
   In the existing constraints CSV this is
   `(delta_upper_ppm - delta_lower_ppm) / 2` for an `interval` row with
   `interval_type: HPD` and `probability: 0.68`.
2. If that interval is absent, use the **99.7% HPD upper endpoint itself**:
   `depth_ppm` from an `hpd_upper_endpoint` row with `probability: 0.997`.
   It is not divided by three or otherwise converted into a standard deviation.

The supplied HD149026b inputs therefore use **4.614919314678504 ppm for TESS**
(68% HPD half-width) and **24.534784902052064 ppm for CHEOPS** (99.7% HPD upper
endpoint). These are adopted observational scales, **not asserted to be 1σ
uncertainties**. `r_obs = 0.2` means W1 is one-fifth of that band's adopted scale.
Ratios based on different scale kinds are not equivalent significance measures;
interpret each with its recorded denominator.

If no supported constraint is available, only `r_obs` is unavailable; the other
metrics are still computed. Multiple matching rows at the selected coverage
level are rejected as ambiguous. A nonpositive/nonfinite scale is rejected.
If both posterior standard deviations are zero, the standardized offset is
undefined, including for identical point masses. Unavailable values are null in
JSON and blank in CSV, with explicit status columns; they are never filled with
zero or silently treated as agreement.

### Tables, provenance, and heatmaps

The command writes `eclipse_prediction_comparison_metrics.csv` and
`eclipse_prediction_comparison_metrics.json`, including the four metrics, both medians and
standard deviations, reference identifiers, observational scale values/kinds/
coverage/source, and status fields. JSON also includes method definitions and
the selected constraint rows. `provenance.json` records input and code hashes,
configuration, methods, and the resolved scales. Use a dedicated statistics
output directory to retain plotting provenance separately.

By default, four annotated heatmaps are saved per band as
`heatmap_BAND_METRIC.png` and `.pdf`. Rows are datasets; columns are model IDs in
first-appearance order. Missing dataset/model combinations show “—”; undefined
metrics show “N/A”; the reference cell is marked. Signed offsets use a diverging
color scale centered on zero; Wasserstein distances and `r_obs` use sequential
scales starting at zero. Color limits are computed independently for each panel,
so compare annotated values rather than colors across bands. The `r_obs` heatmap
explicitly labels the denominator and its HPD interpretation.

The optional `--plot-config` reuses `models` labels and `dpi`. A `heatmaps` object
can set `width` and `height` in inches, `signed_cmap` (default `RdBu_r`), and
`distance_cmap` (default `viridis`). Other eclipse-prediction plot options, including KDE and
x-axis settings, are not used. Add `--no-plots` to produce statistics and
provenance without importing the plotting module.
