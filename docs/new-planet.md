# A new planet from scratch

Start with a new directory such as `planets/MyPlanet/`. Run commands below from
the repository root. Preparation has two independent parts: the stellar spectrum
and the filter metadata. Neither command reads an experiment JSON or infers
filters from its `selection`.

## 1. Create the input layout

```bash
mkdir -p planets/MyPlanet/{inputs,experiments,analyses,plots}
```

The required runtime inputs are:

| File | Purpose |
| --- | --- |
| `inputs/stellar.json` | Stellar parameters and source references |
| `inputs/stellar_spectrum.npz` | Stellar wavelength and surface-flux arrays |
| `inputs/manifest.json` | Matching stellar snapshot and response detector metadata |
| `inputs/measurements.csv` | Eclipse depths and uncertainties |
| `experiments/retrieval.json` | Model, priors, sampler, input paths and measurement selection |

A published filter bundle is also required for the workflow below; it is shared
outside the planet directory through `filters_path`. A spectral-bin table is
needed only for response-integrated spectral bins. Analysis and plotting JSON
files are optional, but useful for reproducible choices.

Private planet folders are ignored by Git by default; only `HD149026b_example`
is explicitly included.

## 2. Define the system and prepare its stellar spectrum

Create `stellar.json` with your own values and source references. The example's
file illustrates the fields; do not retain another star's parameters. For the
built-in PHOENIX preparation, supply `stellar_teff_K`, `stellar_logg_cgs` and
`stellar_metallicity_dex`. Configure radius ratio separately in the experiment.
Then run:

```bash
python -m taurex_analysis prepare-stellar planets/MyPlanet/inputs
```

This prepares only the stellar spectrum and stellar manifest entries. It
preserves filter metadata and does not read or rewrite response files. It automatically selects surrounding temperature, gravity and metallicity
points from the PHOENIX catalog and rejects out-of-grid requests. See
[stellar preparation](prepare-stellar.md) for the algorithm and validation.
For a star not covered by that workflow, supply a suitably prepared spectrum using the procedure
in [input stellar spectrum](stellar-spectrum.md). That page describes units,
array keys, sources and the required matching `manifest.json` stellar snapshot.
Do not use the example's spectrum for an unrelated star.

## 3. Register the filter responses

Choose an existing bundle, or create one following [filter library](filters.md).
Register the required photometric bands or spectral parent responses:

```bash
python -m taurex_analysis prepare-filters planets/MyPlanet/inputs \
  --library resources/filters/responses-ba0a74ab22aaad5d \
  --bands IRAC1 IRAC2
```

This validates the bundle hashes, response CSVs and detector conventions, then
copies the selected entries from `library.json` into the planet manifest's
`filters` object. It preserves stellar and other manifest entries. Existing
filter entries remain and must also match this bundle; remove unwanted entries
explicitly when changing the response set.

Use exact response names here, not measurement groups. This command does not
download or generate curves and does not copy the bundle into the planet folder.
Missing responses are errors. Include bands you intend to predict as well as
those you fit. The stellar spectrum must cover all registered responses.
These two preparation commands can be run in either order.

For spectral observations, add a CSV with columns `band,parent_response,lower_um,upper_um`
and set `"spectral_bins": "your_bins.csv"` in the manifest. Each bin must lie
within its registered parent response, with a distinct band name and a measurement
wavelength strictly inside its edges. Bin definitions are observation-specific.

## 4. Write the measurement catalog

`measurements.csv` uses this format (illustrative values only):

```csv
band,wavelength_um,depth_ppm,sigma_ppm,enabled,reference,group
IRAC1,3.6,400,30,true,Your measurement source,IRAC
IRAC2,4.5,340,60,true,Your measurement source,IRAC
```

The first four columns are required; `enabled`, `reference` and `group` are
optional. Use unique band names, positive wavelengths and uncertainties, and
finite depths. Depths and their one-sigma uncertainties are in ppm. The
likelihood assumes independent Gaussian errors.

An experiment's `selection` matches a row's `band` or its `group`. An explicit
selection takes precedence over the catalog's `enabled` flag. For photometry,
`band: IRAC1` maps to manifest entry `filters.IRAC1` and bundle file `IRAC1.csv`.
For spectral bins it maps through the bin table to a parent response.

## 5. Configure the retrieval and analysis

Copy the example experiment as a starting point:

```bash
cp planets/HD149026b_example/experiments/blackbody_fullSpitzer.json \
  planets/MyPlanet/experiments/retrieval.json
```

Edit `planet`, `selection`, priors and model settings for your target. Set
`inputs` to `../inputs` and `filters_path` to your selected bundle, relative to
the experiment JSON. The default catalog is `inputs/measurements.csv`; an explicit
`measurements` path can select another file. Only parameters listed in `priors`
are fitted. In particular, replace the example radius-ratio prior with your
own constraint, or remove that prior and set `model.fixed.radius_ratio` explicitly.

For an atmospheric model, configure the temperature profile, chemistry, planet
mass/radius and absorbers as described in [configuration](configuration.md) and
[temperature parameters](parameters.md). Supply TauREx planet settings in
`model.settings.planet`; stellar metadata does not contain planetary parameters. Obtain and configure [opacity data](external-data.md).

Optionally create `analyses/default.json`, for example:

```json
{
  "bands": [],
  "posterior_draws": 200,
  "wavelength_um": [0.3, 25, 2000]
}
```

`bands` adds predictions to fitted bands; register their responses first.
Choose a wavelength range covered by your stellar spectrum. Atmospheric models
use their native spectral grid. See [plot configuration](plotting.md) for optional
plot settings.

## 6. Check, retrieve and inspect

```bash
python -m taurex_analysis retrieve planets/MyPlanet/experiments/retrieval.json \
  --output runs/MyPlanet/check01 --check

python -m taurex_analysis run planets/MyPlanet/experiments/retrieval.json \
  --analysis-config planets/MyPlanet/analyses/default.json \
  --output runs/MyPlanet/run01
```

Inspect the check results and verify units, sources and response coverage before
sampling. Assess convergence and the physical model before interpreting results.
The [getting-started example](getting-started.md) also shows separate stage commands.

## The older combined preparation command

`prepare INPUTS` remains the original instrument-specific reference workflow:
it rebuilds the reference instrument curves and stellar spectrum, replacing the
manifest. It is not needed for this new-planet procedure. Prefer `prepare-stellar`
and `prepare-filters` for independent preparation, and `publish-filters` when
creating a new response bundle.
