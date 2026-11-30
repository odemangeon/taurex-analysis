# HD149026b worked example

This tracked example fits a blackbody to five Spitzer eclipse measurements.
It includes the prepared stellar spectrum, stellar metadata, measurement catalog,
and experiment/analysis/plot configurations. Responses are read from the shared
repository bundle through the experiment's relative `responses_path`.

See [Getting started](../../docs/getting-started.md) for executable commands.
Measurements retain their source references; stellar source/interpolation
metadata are in `inputs/stellar.json` and `inputs/manifest.json`. PHOENIX source
FITS files are not needed at runtime and are not bundled. The manifest retains
their original hashes and source URLs. No private planet directory is required.

Write results under the repository's ignored `runs/` and `analyses/` directories.

The included spectrum preserves the historical +0.3 dex preparation documented
in the manifest. Running `prepare-stellar` again uses `stellar_metallicity_dex`
(+0.36) and does not reproduce that historical grid choice.
