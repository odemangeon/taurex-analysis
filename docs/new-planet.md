# A new planet from scratch

Start with a new directory such as `planets/MyPlanet/`. Run commands below from
the repository root. Assuming that you have all the required [opacity sources](external-data.md), the independent steps are: 
1. create the input layout,
2. Create the stellar spectrum,
3. Create or select the responses bundle,
4. Create the measurements file and spectral bin definitions,
5. Configure the retrieval model and parameters.

## 1. Create the input layout

```bash
mkdir -p planets/MyPlanet/{inputs,experiments,analyses,plots}
```

*These private planet folders are ignored by Git by default; only `HD149026b_example` is explicitly included.*

The required runtime inputs are:

| File | Purpose |
| --- | --- |
| `inputs/stellar.json` | Stellar parameters and source references. The exact name of this file can be changed and several such files can exist in this folder. |
| `inputs/stellar_spectrum.npz` | Stellar wavelength and surface-flux arrays. Only the file with this exact name will be used. |
| `inputs/manifest.json` | Matching stellar snapshot and response response metadata. Only on such file with the exact name should exist. |
| `inputs/measurements.csv` | Eclipse depths and uncertainties. |
| `experiments/retrieval.json` | Model, priors, sampler, input paths and measurement selection. The exact name of this file can be changed and several such files can exist in this folder. |
| `resources/responses/responses-4524334a20052a2c` | Instruments response bundle |
| `inputs/spectral_bins.csv` | A spectral-bin table is needed only if you analyse spectroscopic measurements. |
| `analyses/analysis_config.json` | (Optional) Configuration for some of the post-processing analyses. The exact name of this file can be changed and several such files can exist in this folder.  |
| `plots/plot_config.json` | (Optional) Configuration for some of the plots. The exact name of this file can be changed and several such files can exist in this folder. |

The process to create these files is described in the next steps.

## 2. Create the stellar spectrum

You need to prepare/create the stellar spectrum and fill in the associated stellar entries in `inputs/manifest.json`. 
You can do that manually or via a automatised workflow. The procedure to do so is described here: [input stellar spectrum](stellar-spectrum.md).
Do not use the example's spectrum for an unrelated star.

## 3. Write the measurements file and spectral bin definitions

`measurements.csv` uses this format (illustrative values only):

```csv
measurement_id,band,wavelength_um,depth_ppm,sigma_ppm,enabled,reference,group
IRAC1,IRAC1,3.6,400,30,true,Your measurement source,IRAC
IRAC2,IRAC2,4.5,340,60,true,Your measurement source,IRAC
```

The first four columns are required; `measurement_id`, `enabled`, `reference`
and `group` are optional. 
A missing or blank `measurement_id` defaults to the band name. 
Measurement IDs must be unique across the catalog. 
Use positive wavelengths and uncertainties, and finite depths. Depths and their one-sigma uncertainties are in ppm.
The likelihood assumes independent Gaussian errors.

To fit multiple independent observations in one band, give each a measurement ID:

```csv
measurement_id,band,wavelength_um,depth_ppm,sigma_ppm,group
IRAC1_visit1,IRAC1,3.6,400,30,IRAC
IRAC1_visit2,IRAC1,3.6,420,40,IRAC
```

Both rows use the same band response and model prediction, with a separate
likelihood contribution for each observation and its uncertainty.

An experiment's `selection` matches a row's `measurement_id`, `band`, or `group`.
Selecting a band includes all its observations; selecting an ID includes that
observation (and any other rows matching that selector as a band or group).

When loading a saved run, postprocessing checks the observations saved in
`observations.json` against the current catalog by measurement ID (falling back
to band names if not provided). Their band, wavelength, depth, and uncertainty
must match. Extra observations, row order, numeric formatting, and changes to
`enabled`, `reference`, or `group` are allowed. Saved observations remain the
inputs for postprocessing. postprocessing records the measurement validation and current catalog hash.

An explicit selection takes precedence over the catalog's `enabled` flag. For photometry, `band: IRAC1` maps to manifest entry `responses.IRAC1` and bundle file `IRAC1.csv`.

If the experiments includes spectroscopic observations (like observations from JWST NIRCam for example), you need to create a CSV file that describes the bondaries of the spectral bins and the parent instrumental response. Create a file with columns `band,parent_response,lower_um,upper_um`. Here is an example

```csv
band,parent_response,lower_um,upper_um
NIRCAM-F322W2-2.36,NIRCAM-F322W2,4.10,4.20
NIRCAM-F322W2-2.38,NIRCAM-F322W2,4.20,4.30
```

`NIRCAM-F322W2-2.36` can be anything you like but best to make it descriptive. Here we adopted `NIRCAM-F322W2-2.36` for a bin centered at 2.36 um from the JWST NIRCam instrument using the filter F322W2. The exact same name needs to be used in the `measurements.csv` to report the eclipse depth measured in this bin.
In this example `NIRCAM-F322W2` provided in the `parent_response` column must correspond to an instrument response in the response library (a `NIRCAM-F322W2.csv` file must exist there).

Finally, you need to include this file in the manifest with the following entry

```json
{
 "spectral_bins": "spectral_bins.csv"
}
```

This is just a fragment of the manifest (`inputs/manifest.json`).

## 4. Create or select the instrument responses bundle

Choose an [existing bundle](response-catalog.md), or create one following [instruments library](responses.md).

### Validation and manifest update

Then you need to register the required photometric bands or spectral parent responses:

```bash
python -m taurex_analysis prepare-responses planets/MyPlanet/inputs \
  --library resources/responses/responses-d481bfb849fbaf50/ \
  --bands IRAC1 IRAC2 CHEOPS TESS
```

This validates the bundle hashes, response CSVs and response conventions, then copies the selected entries from `library.json` (which is part of the bundle) into the `inputs/manifest.json`'s `responses` object. It preserves other manifest entries. 
Existing response entries remain and must also match this bundle; remove unwanted entries explicitly when changing the response set.

Use exact response names here (not measurement groups, see measurements file section below). 
This command does not download or generate curves and does not copy the bundle into the planet folder.
Missing responses are errors. 
Include bands you intend to predict as well as those you fit.
The stellar spectrum must cover all registered responses.

### Bundle selection for the experiment

You also need to provide the path to the selected bundle in the experiment's file:
```json
{
  "responses_path": "../../../resources/responses/responses-d481bfb849fbaf50"
}
```

This is just a fragment of the experiment files ('experiments/retrieval.json')

## 5. Configure the retrieval

Copy the example experiment as a starting point:

```bash
cp planets/HD149026b_example/experiments/blackbody_fullSpitzer.json \
  planets/MyPlanet/experiments/retrieval.json
```

Edit `planet`, `selection`, priors and model settings for your target. Set
`inputs` to `../inputs` and `responses_path` to your selected bundle, relative to the experiment JSON. 
The default catalog is `inputs/measurements.csv`; an explicit `measurements` path can select another file. 
Only parameters listed in `priors` are fitted. In particular, replace the example radius-ratio prior with your own constraint, or remove that prior and set `model.fixed.radius_ratio` explicitly.

For an atmospheric model, configure the temperature profile, chemistry, planet mass/radius and absorbers as described in [configuration](configuration.md) and [temperature parameters](parameters.md).
Supply TauREx planet settings in `model.settings.planet`; stellar metadata does not contain planetary parameters. Obtain and configure [opacity data](external-data.md).

## 6. Configure the band predicted during post-processing

Optionally create `analyses/default.json`, for example:

```json
{
  "bands": ["CHEOPS", "TESS"],
  "posterior_draws": 0,
  "wavelength_um": [0.3, 25, 2000]
}
```

`bands`: Adds prediction bands to the fitted bands. No measured eclipse depth in these bands is required at this point. Their responses must have already been registered during the [response bundle selection](new-planet.md#validation-and-manifest-update).
You can only select bands covered by your stellar spectrum. 

`posterior_draws`: `0` uses all positive-weight posterior samples. A positive number limits evaluations through resampling.

`wavelength_um`: 	Sets the blackbody spectral grid: minimum, maximum, and number of points. Atmospheric models use their native grid.

## 7. Configure the plots

See [plot configuration](plotting.md) for optional plot settings.

## 8. Check, retrieve and inspect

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
