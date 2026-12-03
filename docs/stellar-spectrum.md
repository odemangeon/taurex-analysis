# Input stellar spectrum

Both blackbody and atmospheric eclipse models need a stellar surface spectrum
to convert planetary emission into a planet/star flux ratio. The retrieval automatically reads that spectrum from its configured `inputs/stellar_spectrum.npz`. The `experiments/retrieval.json` file define, via the entry `inputs`, the path to that `inputs` folder. There is no separate stellar-spectrum path setting.

## Runtime files

### The stellar_spectrum.npz file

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

### The stellar.json file

`stellar.json` records the stellar parameters, their sources, and optional
persistent PHOENIX grid selections in `phoenix_grid` (`teff_K`, `logg_cgs`,
`metallicity_dex`). Omitted axes are interpolated at the measured parameters.
See [grid selection](prepare-stellar.md#pin-selected-axes-to-grid-values).
For example, the reference HD149026b setup uses these fields (additional source notes are allowed):

```json
{
  "stellar_teff_K": 6162.0,
  "stellar_logg_cgs": 4.37,
  "stellar_metallicity_dex": 0.36
}
```

Temperature is in kelvin, logg is log₁₀(g / cm s⁻²), and metallicity is
[M/H] in dex relative to solar.

`inputs/manifest.json` must contain a `stellar` object identical to the complete
`stellar.json`. 
This catches changes in stellar settings without corresponding input preparation. Changing stellar parameters in JSON alone does not affects the spectrum `inputs/stellar_spectrum.npz`.

There are two main ways to create and fill-in these files: Manually or automatically via the `prepare-stellar` workflow.

## Manually create or provide a stellar spectrum.

If you provide the stellar spectrum manually. You need to create the `inputs/stellar_spectrum.npz` file: 

```python
import numpy as np

# wavelength_um and surface_flux are your prepared arrays in the units above.
np.savez('planets/MyPlanet/inputs/stellar_spectrum.npz',
         wavelength_um=wavelength_um,
         surface_flux_W_m2_um=surface_flux)
```

where `wavelength_um` and `surface_flux` are the wavelength and surface flux arrays respectively, be careful to provide them in the correct units (see above). 

Create `stellar.json` following the structure provided above to provide the stellar parameters corresponding to the provided spectrum. You can also add a `stellar_source` entry to describe the source of these parameters and a `spectrum_source` entry to describe the origin of the provided spectrum and `spectrum_processing` to document its processing if relevant.
Validate wavelength coverage, resolution and flux normalization before writing:

Copy the full content of `stellar.json` into the `inputs/manifest.json`'s `stellar` entry. 
If relevant, also record source paths, URLs and SHA256 hashes of the source files used to generate the spectrum under `files` and describe your processing of those files under `spectrum_processing` or any other relevant entry like the  `phoenix_interpolation` entry does for the HD149026b example does.

## Use the prepare-stellar workflow.

There is a dedicated workflow to help you create the stellar spectrum and fill-in the `inputs/manifest.json` which is described in [prepare stellar workflow](prepare-stellar.md)

## Validate and saved provenance for runs.

Point a new experiment to these inputs and perform a retrieval `--check` before
sampling. Saved run provenance records the stellar input hash; retain the original
files for reproducibility.
