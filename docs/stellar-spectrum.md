# Input stellar spectrum

Both blackbody and atmospheric eclipse models need a stellar surface spectrum
to convert planetary emission into a planet/star flux ratio. Each planet supplies
`inputs/stellar_spectrum.npz`; the experiment's `inputs` path selects that folder.
There is no separate stellar-spectrum path setting.

## Runtime files and units

The NPZ contains two one-dimensional arrays of equal length:

| Key | Meaning |
| --- | --- |
| `wavelength_um` | Increasing wavelength grid in µm |
| `surface_flux_W_m2_um` | Stellar surface spectral flux in W m⁻² µm⁻¹ |

Supply finite, nonnegative flux with positive integrated flux on a finite, positive, strictly increasing grid.
This is surface flux, not flux received at Earth or specific intensity. Do not
apply a distance/radius dilution factor or an extra factor of π to a spectrum
already expressed as surface flux.

The spectrum must cover all response curves declared in the planet manifest
and all wavelengths requested by the model or post-processing. Interpolation
is linear and extrapolation is rejected. Preserve enough spectral resolution
for band integration to retain stellar absorption features.

`stellar.json` records only the stellar parameters and their sources. For example, the
reference HD149026b setup uses these fields (additional source notes are allowed):

```json
{
  "stellar_teff_K": 6162.0,
  "stellar_logg_cgs": 4.37,
  "stellar_metallicity_dex": 0.36
}
```

`manifest.json` must contain a `stellar` object identical to the complete
`stellar.json`, alongside its `filters` and source metadata. This catches changes
in stellar settings without corresponding input preparation. Changing stellar
parameters in JSON alone does not regenerate the spectrum.

## Prepare the stellar spectrum

Use `python -m taurex_analysis prepare-stellar INPUTS` for automatic PHOENIX grid
selection and interpolation in temperature, gravity and metallicity. See
[Prepare a stellar spectrum](prepare-stellar.md) for configuration, grid limits,
validation, caching and recorded provenance. Filter metadata is preserved.

## What the legacy `prepare` command does

`prepare` is a combined, instrument-specific input preparation workflow. It
prepares IRAC1–4, IRS16, CHEOPS and TESS responses, optionally NIRCam parents and
observation-specific bins, then interpolates a PHOENIX stellar spectrum and
writes a new manifest. It is neither a generic filter downloader nor the
standalone `prepare-stellar` command. It replaces the manifest, including custom
filter entries. See [filter library](filters.md) for creating custom responses
without invoking it.

For the supported reference workflow, use a fresh independent copy:

```bash
cp -RL planets/HD149026b/inputs /tmp/new-planet-inputs
rm -f /tmp/new-planet-inputs/filters/library.json
python -m taurex_analysis prepare /tmp/new-planet-inputs \
  --nircam-literature data_litterature_HD149026.csv
```

Edit the copied `stellar.json` before running if appropriate. `-L` copies linked
responses as independent files; preparation refuses to overwrite shared files
through symlinks. The workflow requires the supplied IRS16 source CSV and, for
NIRCam, the required source tables and complete observation-specific literature
catalog (the `--nircam-literature` path is relative to the staging inputs
directory). Missing downloadable sources are fetched; cached files are reused.
Do not use this reference literature catalog for another planet's bin definitions.
Omit `--nircam-literature` if no NIRCam preparation is required.

## Supply a spectrum for another star

Choose an atmosphere grid and stellar parameters appropriate to the star, obtain
its surface flux, and perform the necessary interpolation and unit conversions.
Keep the original files and document their origin, grid choices and processing.
Validate wavelength coverage, resolution and flux normalization before writing:

```python
import numpy as np

# wavelength_um and surface_flux are your prepared arrays in the units above.
np.savez('planets/WASP14b/inputs/stellar_spectrum.npz',
         wavelength_um=wavelength_um,
         surface_flux_W_m2_um=surface_flux)
```

Update `stellar.json` for this star and copy the full object into the manifest's
`stellar` entry. Preserve the manifest's filter entries and any bin definitions.
Record source paths, URLs and SHA256 hashes under `files`, and describe your
interpolation separately, as the reference `phoenix_interpolation` entry does.
The [filter guide's hash commands](filters.md#3-create-the-staging-manifest-and-record-hashes)
work for stellar source files too. Do not retain interpolation metadata from a
different star. Do not run `prepare` afterward unless you intend to replace these
inputs with its supported workflow.

Point a new experiment to these inputs and perform a retrieval `--check` before
sampling. Saved run provenance records the stellar input hash; retain the original
files for reproducibility.
