# Instrument responses

A response library is a reusable bundle of instrument responses. 
An instrument response should describe the response of the full instruments: all the optics and the detector efficiency. For ground based instruments it's best to also include the Earth atmosphere's transmission. Contributions that impact the throughput in a non-chromatics way (within the instrument's bandpass) are not strictly necessary to include as they will divide out when computing the planet/star flux ratio. 
See the [tracked-library catalog](response-catalog.md) for the current reference
bundle, other selected bundles, their contents, source acknowledgements and
preparation assumptions. Each bundle’s `library.json` holds its detailed inventory.

An experiment selects one bundle with the `responses_path` entry in `experiments/retrieval.json`, relative to the experiment
JSON's location (or an absolute path, with `~` supported). 
The planet's `inputs/manifest.json` selects the responses to load and records their response conventions. Those entries must exactly match the corresponding entries in the bundle's
`library.json`; the planet can select a subset. Omitting `responses_path` uses
`inputs/responses/`.

Observation-specific spectral bins stay with the planet inputs, not in the
library. For example, `inputs/NIRCAM_bins.csv` defines bins within the NIRCam
parent responses. Check the selected bundle’s coverage in its metadata;
observations outside that coverage require new parent curves.

## Create a new library

Run the commands below from the repository root in the installed project
environment.

### 1. Collect the responses and theirs provenance

Obtain the instrument's response table and check its wavelength units, response units, and that it describes the full instrument throughput, including detector efficiency. 
Record the actual source URL, version, citation and any processing you perform. Check the response convention.

Create a working folder for the new response library, for the purpose of this explanation lets call it `</tmp/newlibrary>`. The expected final layout of this directory is: 

```Plain text
</tmp/newlibrary>
├── manifest.json
└── responses/
    ├── instrumentbandpassX.csv
    ├── instrumentbandpassX.xml                  # Optional
    ├── ...
    └── source_files/
        └── instrumentbandpassX_sourcefile1.dat  # Optional
        └── ...
```

Inside `</tmp/newlibrary>`, you can create the folder layout like so

```bash
mkdir -p responses responses/source_files
```

`source_files` is meant to contain the source files used to produce the instrument responses (like `instrumentbandpassX_sourcefile1.dat` in the example layout above), not the responses that will be used.
The code uses instrument responses in the form of CSV files (like `instrumentbandpassX.csv` in the example) which are describes below.

### 2. Write the response CSV files

For each instrument response you need to need to create an instrument response CSV file which should be located in `</tmp/newlibrary>/responses`. It needs to have exactly two columns:

```text
wavelength_um,response
1.50,0.0
1.58,0.8
1.66,0.0
```

These numbers illustrate the format only.
Wavelengths must be positive, finite, strictly increasing and in micrometres. 
Responses must be finite, nonnegative and not all zero. Include the relevant response support and document any truncation or treatment of negative values.

Convert source wavelengths explicitly: nm / 1000 or Å / 10000 gives µm. Convert
percent transmission to a fraction if applicable. Do not multiply a photon
response by wavelength if the detector is a photon counting detector. Integration applies this factor once and automatically. You will provide the type of response (photon counting or energy measuring) in the next step.

A constant response normalization can be applied. It cancels in the band flux ratio, but its wavelength dependence does not.

Optionally you can create an XML metadata file to imput some information about the response function. If supplied, its base name should be the same as the CSV file, only the extension should differ (`instrumentbandpassX.xml` in our current example).

The base name of the file (`instrumentbandpassX` in our example), is the one that will need to be used to associate a measured eclipse depth to its instrument response. A descriptive but compact name is convenient. 

### 3. Create the staging manifest

Create the staging `</tmp/newlibrary>/manifest.json` file which describe the content of the new library, define the instrument response naming convention, define the response convention and record the SHA256 hashes to avoid silent changes in the responses.
The format of its is:

```json
{
  "responses": {
    "instrumentbandpassX": {
      "id": "Instrument.bandpassX.dateofpublicationofsource...",
      "response_type": "photon"
    }
  },
  "preparation_metadata": {
    "instrumentbandpassX.csv": {
      "derived_from": "<list here the source files that you used to create instrumentbandpassX.csv>",
      "processing": "<your processing description>"
    },
    "source_files/instrumentbandpassX_sourcefile1.dat": {
      "url": "<your source URL>"
    }
  }
}
```

You need to create a `responses`'s entry for each instrument response that you want to include in the bundle. In the example above the only response included is `instrument_bandpassX`. The name of the entry must exactly match the name of the CSV file containing the response, `instrument_bandpassX.csv` in the example.

`id` is your instrument response identifier/description. It is descriptive metadata; the code does not use it to select a file or match a measurement. Use a more specific provider identifier when available. 

`response_type` describes the convention of the supplied response curve:
- `"photon"`: integration of surface flux per unit wavelength multiplies the
  stored response by wavelength once.
- `"energy"`: integration uses the stored response without that extra factor.
Choose this from the published curve's definition, not just the detector hardware.
A curve with photon-counting wavelength weighting already included must not
receive that factor again. Do not pre-weight a curve declared as `"photon"`.
This `response_type` entry is what is used at runtime. If this information is also provided in the XML file associated to an CSV response, it is purely cosmetic.

`preparation_metadata` records information about the sources and the processing applied to generate the instrument response CSV file. It is optional for publication but useful for scientific traceability. As in the example above, we suggest that you provide one entry per instrument response called `<name of the instrument response>.csv`. Inside this entry, provide two entries `derived_from` and `processing`. `derived_from` list the source files in the `responses/source_files` folder that were used to generate the CSV file. `processing` describe the procedure that you used to process these files into the response CSV file.

Only top-level `preparation_metadata` entries matching files included in the
bundle are retained. Keys are paths relative to the response directory, with
an optional `responses/` prefix.q If no metadata entries match,
publication emits a warning that `preparation_metadata` is empty, but still
completes.

### 4. Publish the bundle

Run this command from the repository root (taurex_analysis, not the working folder `</tmp/newlibrary>`):

```bash
python -m taurex_analysis publish-responses </tmp/newlibrary> \
  --library resources/responses
```

The command prints a `resources/responses/responses-<hash>/` directory. It copies
all declared response CSVs, matching XML files and files under `source_files/`,
and generates `library.json` with this structure:

```json
{
  "schema_version": 1,
  "responses": {
    "instrumentbandpassX": {
      "id": "Instrument.bandpassX.dateofpublicationofsource..",
      "response_type": "photon"
    }
  },
  "files": {
    "instrumentbandpassX.csv": "<computed SHA256>",
    "source_files/instrumentbandpassX_sourcefile1.dat": "<computed SHA256>"
  },
  "preparation_metadata": {
    "instrumentbandpassX.csv": {
      "derived_from": "responses/source_files/instrumentbandpassX_sourcefile1.dat",
      "processing": "<your processing description>",
    },
    "source_files/instrumentbandpassX_sourcefile1.dat": {
      "url": "<your source URL>",
    }
  }
}
```

The `responses` entry is a copy of the manifest's entry of the same name.
`preparation_metadata` contains the matching entries from the staging manifest's top-level `preparation_metadata` mapping. The published `files` mapping is generated by the command and contains the computed SHA256 hashes of all included CSV, XML and source files.

Do not write this file yourself. Publishing identical inputs reuses and verifies the existing version; changed inputs produce a new version. Publication checks file integrity, not the scientific correctness of units or response conventions.

Publication does not automatically make a bundle part of the repository's tracked collection. Most working bundles can stay local. To adopt a new reference or retain an additional project bundle, update the `.gitignore` allowlist and the [tracked-library catalog](response-catalog.md).

### 5. Update an existing library

To add or modify one or several responses of an existing bundle, copy the desired CSVs, optional XMLs and sources into the you library working directory (`</tmp/newlibrary>`), and merge their `responses` and `files` metadata before publication.

### 6. Connect the library with a planet experiment/retrieval

Publication of a bundle doesn't update the planet manifest.
So after publishing the bundle, register the responses you want to use in the
planet's `inputs/manifest.json`:

```bash
python -m taurex_analysis prepare-responses INPUTS \
  --library BUNDLE \
  --bands RESPONSE_NAME_1 RESPONSE_NAME_2
```

Replace the placeholders before running the command:

- `INPUTS`: the planet's input directory, for example `planets/MyPlanet/inputs`,
- `BUNDLE`: the published directory printed in step 4, for example
  `resources/responses/responses-<hash>`. Here `--library` selects an existing
  bundle; unlike `publish-responses`,
- `RESPONSE_NAME_1 RESPONSE_NAME_2`: one or more exact keys from the bundle's `responses` object, such as `instrumentbandpassX`. Use the key rather than its descriptive `id`, and omit the `.csv` extension. These are response names, not measurement-group names. You need to list here the measurements and prediction bands.

The command checks the bundle hashes, response CSVs and response conventions, then copies the selected metadata into the planet manifest's `responses` object.
It preserves stellar metadata, spectral-bin settings and existing response entries.
Every retained response must also exist in the selected bundle with matching
metadata; remove unwanted entries explicitly when changing libraries. No response files are copied into the planet's input directory.

Alternatively, merge the selected `responses` entries from the bundle's
`library.json` into the planet's `inputs/manifest.json` yourself. 

Next, point the experiment JSON file to the same bundle. For an experiment saved as
`planets/MyPlanet/experiments/retrieval.json`, add or update this entry:

```json
"responses_path": "../../../resources/responses/responses-<hash>"
```

This is just a fragment of the experiment JSON. Replace `<hash>` with the published bundle's suffix. The path is relative to the experiment JSON's directory; an absolute path is also supported.

For an ordinary photometric measurement, use the same response name in the
`band` column of `measurements.csv`: for example, `instrumentbandpassX` selects
`instrumentbandpassX.csv`. Include that band, or its measurement group, in the
experiment's `selection`. A standalone photometric response needs no spectral-bin
definition. For a spectral bin, its measurement band name instead matches an
entry in the planet's bin table, whose `parent_response` identifies the registered
response. See [new-planet setup](new-planet.md) for the measurement and bin formats.

Register responses needed for post-processing predictions as well as retrieval
measurements. The [stellar spectrum](stellar-spectrum.md) must cover every
response declared in the planet manifest, including responses not selected
for fitting. See [configuration](configuration.md) for the remaining experiment
settings.

Before sampling, evaluate the configured model with a new or empty output directory:

```bash
python -m taurex_analysis retrieve planets/MyPlanet/experiments/retrieval.json \
  --output runs/MyPlanet/response-check --check
```

Replace `MyPlanet` and the experiment filename with your own names. Loading
verifies bundle hashes and metadata; `--check` evaluates the initial model
without sampling.
