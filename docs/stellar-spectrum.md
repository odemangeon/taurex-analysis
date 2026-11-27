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

Supply finite, positive flux on a finite, positive, strictly increasing grid.
This is surface flux, not flux received at Earth or specific intensity. Do not
apply a distance/radius dilution factor or an extra factor of π to a spectrum
already expressed as surface flux.

The spectrum must cover all response curves declared in the planet manifest
and all wavelengths requested by the model or post-processing. Interpolation
is linear and extrapolation is rejected. Preserve enough spectral resolution
for band integration to retain stellar absorption features.

`system.json` records the stellar parameters and radius ratio. For example, the
reference HD149026b setup uses these fields (additional source notes are allowed):

```json
{
  "planet": "HD 149026 b",
  "stellar_teff_K": 6162.0,
  "stellar_logg_cgs": 4.37,
  "stellar_metallicity_dex": 0.36,
  "phoenix_grid_metallicity_dex": 0.3,
  "radius_ratio_mean": 0.0518,
  "radius_ratio_sigma": 0.0006
}
```

`manifest.json` must contain a `system` object identical to the complete
`system.json`, alongside its `filters` and source metadata. This catches changes
in system settings without corresponding input preparation. Changing stellar
parameters in JSON alone does not regenerate the spectrum.

## What the existing `prepare` command does

`prepare` is a combined, instrument-specific input preparation workflow. It
prepares IRAC1–4, IRS16, CHEOPS and TESS responses, optionally NIRCam parents and
observation-specific bins, then interpolates a PHOENIX stellar spectrum and
writes a new manifest. It is neither a generic filter downloader nor a
standalone stellar-spectrum command. It replaces the manifest, including custom
filter entries. See [filter library](filters.md) for creating custom responses
without invoking it.

For the supported reference workflow, use a fresh independent copy:

```bash
cp -RL planets/HD149026b/inputs /tmp/new-planet-inputs
rm -f /tmp/new-planet-inputs/filters/library.json
python -m taurex_analysis prepare /tmp/new-planet-inputs \
  --nircam-literature data_litterature_HD149026.csv
```

Edit the copied `system.json` before running if appropriate. `-L` copies linked
responses as independent files; preparation refuses to overwrite shared files
through symlinks. The workflow requires the supplied IRS16 source CSV and, for
NIRCam, the required source tables and complete observation-specific literature
catalog (the `--nircam-literature` path is relative to the staging inputs
directory). Missing downloadable sources are fetched; cached files are reused.
Do not use this reference literature catalog for another planet's bin definitions.
Omit `--nircam-literature` if no NIRCam preparation is required.

### PHOENIX selection and validation

The current implementation supports only:

- effective temperature 6000–6200 K;
- surface gravity log₁₀(g / cm s⁻²) from 4.0 to 4.5;
- PHOENIX grid metallicity [M/H] = +0.3 dex.

It downloads `phoenixp03_6000.fits` and `phoenixp03_6200.fits` from the STScI
PHOENIX archive under `https://ssb.stsci.edu/trds/grid/phoenix/phoenixp03/`,
caching them in `inputs/phoenix/`. It interpolates the `g40` and `g45` columns
linearly in gravity and then linearly in temperature. Metallicities are not
interpolated: the reference measured +0.36 dex uses the +0.3 dex grid.

FITS wavelengths in Å are multiplied by 10⁻⁴. Flux in erg s⁻¹ cm⁻² Å⁻¹ is
multiplied by 10 to obtain W m⁻² µm⁻¹. Each grid column's integrated flux must
be within 8% of σT⁴; the code does not renormalize it. Source URLs, hashes,
interpolation brackets and validation ratios are recorded in the manifest.

Other stellar parameters require an independently prepared spectrum or an
extension and validation of the grid-selection code. The command does not find
arbitrary PHOENIX brackets automatically.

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

Update `system.json` for this star and copy the full object into the manifest's
`system` entry. Preserve the manifest's filter entries and any bin definitions.
Record source paths, URLs and SHA256 hashes under `files`, and describe your
interpolation separately, as the reference `phoenix_interpolation` entry does.
The [filter guide's hash commands](filters.md#3-create-the-staging-manifest-and-record-hashes)
work for stellar source files too. Do not retain interpolation metadata from a
different star. Do not run `prepare` afterward unless you intend to replace these
inputs with its supported workflow.

Point a new experiment to these inputs and perform a retrieval `--check` before
sampling. Saved run provenance records the stellar input hash; retain the original
files for reproducibility.
