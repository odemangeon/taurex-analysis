# Experiment configuration

Experiment JSON contains:

- `responses_path`: the shared, versioned response directory (supports `~`);

- `schema_version: 1`, `inputs`, `measurements` (optional), and `selection`;
- `model.family`: `blackbody` or `atmosphere`;
- atmospheric `model.settings`: pressure grid, temperature profile, opacity
  datasets/species, planetary mass/radius, and chemistry backend/settings;
- `priors`: ordered fitted parameter names and uniform bounds or Gaussian
  mean/sigma, in the actual fitted coordinates (including log10 coordinates);
- `sampler.backend`, backend-specific `sampler.settings`, and `seed`.

Paths are resolved relative to the experiment JSON, not the current directory.
The saved `experiment.json` contains the resolved configuration. Blackbody
`model.fixed` can set fixed values through model parameter names. Atmospheric
fixed parameters are supplied in the component settings. Atmospheric
`model.settings.planet` must explicitly supply the TauREx planetary mass/radius parameters.

For another planet, add an inputs directory containing `stellar.json`, a
measurement catalog, `stellar_spectrum.npz`, bin definitions and `manifest.json`;
then create experiment JSON files pointing to it and to a shared `responses_path`. No shared Python code needs
planet-name edits. Stellar flux units are W m⁻² µm⁻¹, measurement depths/errors
are ppm, and response convention is defined in the input manifest. The exact
band integration and NIRCam bin-edge conventions are preserved.


Analysis settings are separate: `bands` adds prediction bands to fitted bands,
`posterior_draws: 0` uses every positive-weight sample, and a positive count
requests seeded systematic resampling. `wavelength_um: [min, max, count]`
controls the blackbody spectral grid; atmospheric predictions retain the native
grid. The supplied HD149026b analysis config adds CHEOPS and TESS; the package
does not require those bands for other planets. Resampling may poorly resolve
extreme tails. Brightness temperatures are transformed per sample before
weighted intervals are calculated.

## Schema version and fitted parameters

`schema_version: 1` describes the JSON format, not the experiment or software
version. Leave it unchanged when editing scientific settings.

Only names present in `priors` are sampled. A Gaussian prior still selects a free
parameter. Parameters absent from priors retain configured values or component
defaults. Do not specify equal uniform bounds to fix a parameter; remove its prior.
At least one fitted parameter is required by the retrieval command.

For blackbody models, `model.fixed` supplies explicit values such as
`{"radius_ratio": 0.0518}`. Remove that name from priors as well: the current
implementation does not reject overlap, and sampling overrides the initial value.
For atmosphere models, component settings supply initial/fixed values.

See [temperature parameters](parameters.md) for profile choices, units and naming.

Configure external datasets using the ignored local file described in
[external data](external-data.md). Resolved paths are saved with each run.

For input preparation, see [response library](responses.md) and
[input stellar spectrum](stellar-spectrum.md).

## Radius ratio and measurement brightness temperatures

Every experiment must specify exactly one of these alternatives:

```json
"priors": {
  "radius_ratio": {"type": "gaussian", "mean": 0.0518, "sigma": 0.0006}
}
```

or, with no radius-ratio prior:

```json
"model": {
  "family": "blackbody",
  "fixed": {"radius_ratio": 0.0518}
}
```

These are fragments to merge with the other settings. `model.fixed.radius_ratio`
also applies to atmospheric models. A Gaussian prior initializes the ratio at
its mean; a uniform prior initializes it at its midpoint. The ratio is never
read from the stellar metadata for an experiment-driven model.

Measurement brightness temperatures use the fixed ratio or the weighted median
of the full retrieved radius-ratio posterior. Their uncertainty intervals include
only measurement-depth errors, not radius-ratio uncertainty. `analysis.json`
records the chosen value and source in `measurement_brightness_radius_ratio`.
Posterior model brightness temperatures continue to use each sample's ratio.

New inputs use `stellar.json` and a matching `stellar` entry in the manifest.
The included example uses this layout. Historical `system.json` folders remain
readable so existing input hashes and saved results do not need to be rewritten;
new preparation writes only the stellar layout.
