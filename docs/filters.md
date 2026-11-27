# Filter library

A filter library is a reusable bundle of instrument responses. The current reference filter library is `resources/filters/responses-ba0a74ab22aaad5d/`. Its content, sources and preparation assumptions is described in
[bundle catalog and attribution](filter-catalog.md) along with the other filter libraries available.

An experiment selects one bundle with `filters_path`, relative to the experiment
JSON (or an absolute path, with `~` supported). The planet's `inputs/manifest.json`
selects the responses to load and records their detector conventions. Those
entries must exactly match the corresponding entries in the bundle's
`library.json`; the planet can select a subset. Omitting `filters_path` uses
`inputs/filters/`.

Observation-specific spectral bins stay with the planet inputs, not in the
library. For example, `inputs/NIRCAM_bins.csv` defines bins within the NIRCam
parent responses. The reference parents cover 2.35–4.01 and 3.89–5.03 µm;
observations outside those ranges require new parent curves.

## Create a new library

Run the commands below from the repository root in the installed project
environment. This example adds a response named `WIRCAM-CH4off`; it does not
supply a measured response or assume a particular source file format.

### 1. Collect the response and its provenance

Obtain the instrument team's response table and check its wavelength units,
response units, and whether it describes filter transmission alone or the full
instrument throughput, including detector efficiency. Record the actual source
URL, version, citation and any processing you perform. Check the detector
convention rather than inferring it from the filename.

Create an independent staging directory:

```bash
mkdir -p /tmp/wircam-inputs/filters/source_files
```

Keep the unchanged downloaded table under `filters/source_files/`, for example
`WIRCAM-CH4off-original.dat`. Work on copies, never on a published bundle or the
compatibility links under existing planet inputs.

### 2. Write the response CSV

Create `/tmp/wircam-inputs/filters/WIRCAM-CH4off.csv` with exactly two columns:

```text
wavelength_um,response
1.50,0.0
1.58,0.8
1.66,0.0
```

These numbers illustrate the format only; **they are not WIRCam response data**.
Use the measured response for scientific work. Wavelengths must be positive,
finite, strictly increasing and in micrometres. Responses must be finite,
nonnegative and not all zero. Include the relevant response support and document
any truncation or treatment of negative values.

Convert source wavelengths explicitly: nm / 1000 or Å / 10000 gives µm. Convert
percent transmission to a fraction if applicable. Do not multiply a photon
response by wavelength: integration applies that factor once. Use
`detector_type: 1` / `weighting: "photon"` for photon counting, or
`detector_type: 0` / `weighting: "energy"` for energy counting. A constant response
normalization cancels in the band flux ratio, but its wavelength dependence does
not.

XML metadata is optional. If supplied, name it `WIRCAM-CH4off.xml`; the runtime
integration reads the CSV.

### 3. Create the staging manifest and record hashes

The minimal complete `/tmp/wircam-inputs/manifest.json` is:

```json
{
  "filters": {
    "WIRCAM-CH4off": {
      "id": "WIRCAM-CH4off",
      "detector_type": 1,
      "weighting": "photon"
    }
  },
  "files": {}
}
```

Here `id` is your source identifier; use a more specific provider identifier
when available. The example assumes you have established photon counting.
Neither `stellar.json` nor a stellar spectrum is required to publish filters.

Compute SHA256 hashes with:

```bash
sha256sum /tmp/wircam-inputs/filters/WIRCAM-CH4off.csv \
  /tmp/wircam-inputs/filters/source_files/WIRCAM-CH4off-original.dat
```

Record source and conversion metadata in `files`. For example, this script
adds hashes automatically; replace the two descriptive placeholders before use:

```python
import hashlib
import json
from pathlib import Path

root = Path('/tmp/wircam-inputs')
manifest = json.loads((root / 'manifest.json').read_text())
source = 'filters/source_files/WIRCAM-CH4off-original.dat'
response = 'filters/WIRCAM-CH4off.csv'
manifest['files'][source] = {
    'url': 'REPLACE_WITH_ACTUAL_SOURCE_URL',
    'sha256': hashlib.sha256((root / source).read_bytes()).hexdigest(),
}
manifest['files'][response] = {
    'derived_from': source,
    'conversion': 'REPLACE_WITH_ACTUAL_UNITS_AND_PROCESSING_DESCRIPTION',
    'sha256': hashlib.sha256((root / response).read_bytes()).hexdigest(),
}
(root / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
```

The `files` metadata is optional for publication but useful for scientific
traceability. The publisher computes its own authoritative file hashes; it does
not infer source URLs, units or conversion history, or correct stale hashes
inside your descriptive metadata.

### 4. Publish the bundle

```bash
python -m taurex_analysis publish-filters /tmp/wircam-inputs \
  --library resources/filters
```

The command prints a `resources/filters/responses-<hash>/` directory. It copies
all declared response CSVs, matching XML files and files under `source_files/`,
and generates `library.json` with this structure:

```json
{
  "schema_version": 1,
  "filters": {
    "WIRCAM-CH4off": {
      "id": "WIRCAM-CH4off",
      "detector_type": 1,
      "weighting": "photon"
    }
  },
  "files": {
    "WIRCAM-CH4off.csv": "<computed SHA256>",
    "source_files/WIRCAM-CH4off-original.dat": "<computed SHA256>"
  },
  "preparation_metadata": {
    "WIRCAM-CH4off.csv": {
      "derived_from": "filters/source_files/WIRCAM-CH4off-original.dat",
      "conversion": "<your processing description>",
      "sha256": "<recorded SHA256>"
    },
    "source_files/WIRCAM-CH4off-original.dat": {
      "url": "<your source URL>",
      "sha256": "<recorded SHA256>"
    }
  }
}
```

Do not write this file yourself. The directory identity includes both contents
and metadata. Publishing identical inputs reuses and verifies the existing
version; changed inputs produce a new version. Publication checks file integrity,
not the scientific correctness of units or response conventions.

One experiment uses one bundle. To combine this response with existing filters,
copy the desired CSVs, optional XMLs and sources into staging, and merge their
`filters` and `files` metadata before publication. Include every response that
the planet manifest will declare. Add the resulting bundle and its source notes
to `resources/filters/ATTRIBUTION.md`; retain old versions used by saved runs.

### 5. Connect the planet and experiment

Use `prepare-filters INPUTS --library BUNDLE --bands WIRCAM-CH4off` to
register the response in the planet manifest (see [new-planet setup](new-planet.md)).
Alternatively, merge the staging `filters` entries into the planet's `inputs/manifest.json`.
Preserve its existing `stellar` metadata and any spectral-bin settings.
Every declared response must exist in the chosen bundle, with exactly matching
metadata. Publication does not update this planet manifest automatically.

For an experiment under `planets/WASP14b/experiments/`, set:

```json
"filters_path": "../../../resources/filters/responses-<hash>"
```

Replace `<hash>` with the printed suffix. Use the exact band name
`WIRCAM-CH4off` in the measurement catalog and select the corresponding
measurement in the experiment. A standalone photometric response needs no
spectral-bin definition. See [configuration](configuration.md) for experiment
settings and [input stellar spectrum](stellar-spectrum.md) for the stellar input.
The stellar spectrum must cover every response declared in the planet manifest,
including responses not selected for fitting.

Before sampling, run the usual retrieval check with a fresh output directory:

```bash
python -m taurex_analysis retrieve planets/WASP14b/experiments/example.json \
  --output /tmp/wasp14b-filter-check --check
```

Use your actual experiment filename. Loading verifies bundle hashes and metadata;
the check also evaluates the configured model without sampling.
