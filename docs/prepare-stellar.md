# Prepare a stellar spectrum

`prepare-stellar` creates **one stellar surface spectrum** for a specified
Teff, logg and metallicity.

## Configure the stellar parameters

You need to create or edit the planet's [`inputs/stellar.json`](stellar-spectrum.md#the-stellar_spectrumnpz-file) to define the stellar parameters.

## Run the command

From the repository root, in an environment with the `preparation` dependencies:

```bash
python -m taurex_analysis prepare-stellar planets/MyPlanet/inputs
```

Only `stellar.json` is required beforehand. The command creates or updates the
stellar entries in `manifest.json`, preserving other unrelated entries. 

This command uses the PHOENIX spectra grid and interpolate over it to produce a spectrum of the specified stellar parameters.

## Grid discovery and interpolation

### Pin selected axes to grid values

By default, all three axes are interpolated; an exact grid match automatically
uses only that node on its axis. To explicitly select a grid value while keeping
the measured target in `stellar.json`, add persistent settings there:

```json
{
  "stellar_teff_K": 5799.0,
  "stellar_logg_cgs": 4.29,
  "stellar_metallicity_dex": 0.03,
  "stellar_source": "TS3 values",
  "phoenix_grid": {
    "teff_K": 5800.0
  }
}
```

The optional `phoenix_grid` object accepts `teff_K`, `logg_cgs`, and
`metallicity_dex`. Omit a key to interpolate that axis at the measured target;
values must be finite numbers identifying exact available nodes. An omitted or
empty object preserves the default behavior. Normal `prepare-stellar` runs
reuse these settings automatically. Remove a key to stop pinning that axis.

For temporary overrides, use any combination of:

- `--grid-teff K`
- `--grid-logg DEX`
- `--grid-metallicity DEX`

For example, adopt 5800 K while interpolating logg and metallicity:

```bash
python -m taurex_analysis prepare-stellar planets/WASP-95b/inputs --grid-teff 5800
```

To instead use solar metallicity while interpolating temperature and gravity:

```bash
python -m taurex_analysis prepare-stellar planets/WASP-95b/inputs --grid-metallicity 0
```

Pinned values must be exact available grid nodes; they are never rounded or
extrapolated. Pinning all three axes selects one spectrum. Precedence per axis
is **CLI option → `phoenix_grid` setting → measured target for interpolation**.
CLI overrides apply only to the current invocation and do not edit the JSON.
`stellar.json` and the manifest's `stellar` snapshot retain the original target.
The manifest's `phoenix_interpolation` records `target`, `effective_target`, and
`pinned_grid`, alongside the actual corners and weights.

Stdout reports the original target and the nearest available point on either
side of each target coordinate (one point for an exact match or outside the
range), followed by the selected nodes and weights. Temperature availability is
conditional on selected metallicities; gravity availability is common to the
selected temperature/metallicity files and excludes missing or zero-filled
columns. These diagnostics precede bolometric validation, so listed nodes can
still fail that check. Pinning does not bypass validation.

### Selection procedure

The source is the [STScI PHOENIX archive](https://ssb.stsci.edu/trds/grid/phoenix/).
Preparation reads its `catalog.fits`, whose entries associate temperature,
metallicity and gravity with a FITS filename and flux column.

1. Select the nearest metallicities bracketing the target. An exact grid value
   requires only that plane.
2. Find the temperatures available in both selected metallicity planes and
   choose the nearest common temperatures bracketing Teff.
3. Download the required temperature/metallicity files and inspect their gravity
   columns. Missing columns and all-zero placeholder spectra are unavailable.
   Select the nearest gravities common to all selected files that bracket logg.
4. Validate every contributing corner spectrum. No invalid corner is silently
   replaced with a more distant model.
5. Interpolate **surface flux linearly in Teff, logg and [M/H]**, using the product
   of the three axis weights. Between all three axes this uses eight spectra;
   exact grid coordinates reduce that number, down to one at an exact grid node.

Interpolation uses the numerical dex coordinates, not linear metal abundance,
and uses flux rather than log flux. The rectangular cell uses common temperatures
and gravities; it does not interpolate across an incomplete cell.

### Boundaries and unavailable models

The catalog inspected during implementation spans 2000–70000 K, [M/H] −4.0 to
+0.5, and logg 0.0–5.5. **These are outer catalog bounds, not a fully populated
or uniformly validated box.** Some temperatures occur only at certain
metallicities, and usable gravity coverage depends on the selected files.
The code derives its limits from the cached catalog and actual columns rather
than hard-coding these numbers.

A target outside the available range raises an error identifying the parameter,
requested value and available limits. If no common grid exists, preparation
reports that instead. No parameter extrapolation occurs. A catalog-listed model
can still be missing from the server or fail validation; such failures do not
produce a new runtime spectrum.

The archive is not a homogeneous model release. Its
[README](https://ssb.stsci.edu/trds/grid/phoenix/AA_README) describes different
resampling histories and abundance choices, including alpha enhancement for
some metallicities. Interpolation does not remove those differences. Consult
the source model documentation when choosing data for a scientific analysis.

## Units, wavelength coverage and validation

Source FITS wavelengths in Å are multiplied by 10⁻⁴ to obtain µm. Source surface
flux in erg s⁻¹ cm⁻² Å⁻¹ is multiplied by 10 to obtain W m⁻² µm⁻¹. No distance
scaling or extra factor of π is applied.

Each selected spectrum must have a finite, positive, strictly increasing
wavelength grid and finite, nonnegative flux with some positive values. Its
integrated flux divided by σTeff⁴ must lie strictly between 0.92 and 1.08.
Failure names the file, column and measured ratio. The code does not renormalize
bad models or bypass this check to cover more stars.

Source wavelength grids can differ. Preparation uses their union **restricted
to their common wavelength coverage**, interpolating each spectrum linearly onto
that grid without wavelength extrapolation. Consequently, the output coverage
can change with the chosen corners. Check that it covers your instrument responses
and requested spectral predictions before running a retrieval.

## Saved files, cache and provenance

The outputs are:

- `stellar_spectrum.npz`: one wavelength array and one interpolated surface-flux
  array, as described in [input stellar spectrum](stellar-spectrum.md).
- `manifest.json`: the complete stellar snapshot and `phoenix_interpolation`,
  containing target values, all three brackets,
  corner filenames/columns/weights, normalization ratios and wavelength coverage.
- `inputs/phoenix/catalog.fits` and source FITS files in their archive subfolders:
  the local cache. Their URLs and SHA256 hashes are recorded in manifest `files`.

Missing cache files are downloaded; existing files are reused. Once all needed
files are cached, preparation can run offline. To re-download the catalog and
all source FITS files required for the selected stellar parameters, run:

```bash
python -m taurex_analysis prepare-stellar planets/MyPlanet/inputs --force-download
```

Each cached file is replaced only after its download completes. The usual
validation still applies; a fresh download does not bypass bolometric checks.
Old cached spectra can remain on disk, but obsolete `phoenix/` source records
are removed from the active manifest when preparing a different target.

Grid-selection or validation failures preserve the existing runtime NPZ and
manifest, although newly downloaded cache files may remain. A successful run
replaces the stellar spectrum: use a separate input directory if old retrievals
must continue to reference the original bytes. Retrieval provenance hashes the
prepared inputs; hashes do not restore replaced files.

Finally, evaluate the experiment with `retrieve --check` before sampling. See
[a new planet from scratch](new-planet.md) for the complete workflow.
