# External opacity data

Atmospheric retrievals require molecular cross-sections and collision-induced
absorption (CIA) tables. These large datasets are stored outside the repository.
*Note: Blackbody runs do not require any opacity data.*

## Obtain compatible tables

Use the ExoMol opacity catalog for molecular cross-sections and the HITRAN CIA
catalog for collision-induced absorption, retaining the provider's citations.
Download or convert to formats supported by the installed TauREx loaders:

- Molecular cross-sections: TauREx-compatible HDF5 files with `.h5` extensions.
  The loader scans these files and identifies molecules from their metadata.
- CIA: TauREx-compatible `.cia` tables. A provider's raw table is not necessarily
  in this format; check compatibility before using it.

Choose tables covering the species, wavelengths, pressures and temperatures
required by the model. Keep different releases in separate directories. If
multiple scanned files identify the same molecule, the current loader retains
the last encountered candidate; avoid ambiguous duplicate species across the
configured directories. Files matching `*.h5`, `*.hdf5` and `*.cia` are ignored
by Git, although the molecular loader specifically scans `*.h5`.

## Configure local dataset locations

From the repository root:

```bash
cp data-paths.example.json data-paths.local.json
```

Edit the local file to point to your downloaded tables:

```json
{
  "datasets": {
    "exomol-xsec": {"paths": ["~/Data/taurex_data/xsec"]},
    "hydrogen-cia": {"path": "~/Data/taurex_data/cia"}
  }
}
```

`paths` is a list for molecular tables; `path` is a single directory for CIA.
These dataset names are user-chosen identifiers. The local file is ignored by
Git so machine-specific locations need not be committed.

In an atmospheric experiment, select the datasets and required species within
`model.settings`. For example, this is a fragment to merge with the remaining
atmospheric settings:

```json
{
  "model": {
    "family": "atmosphere",
    "settings": {
      "opacity_dataset": "exomol-xsec",
      "cia_dataset": "hydrogen-cia",
      "absorbers": ["H2O", "CO", "CO2"],
      "cia_pairs": ["H2-H2", "H2-He"]
    }
  }
}
```

Match these choices to the model's chemistry configuration and available tables.
The loader searches for `data-paths.local.json` from the experiment folder upward.
To choose a different configuration explicitly:

```bash
export TAUREX_ANALYSIS_DATA_CONFIG=/absolute/path/to/data-paths.local.json
```

Paths inside that file are relative to its own directory; `~` is expanded.
Alternatively, experiments can specify `opacity_paths` and `cia_path` directly.
Those explicit settings take precedence over named datasets. Saved experiments
retain resolved absolute paths and do not need the local mapping to be read again.

## Changes and reproducibility

Dataset names identify locations, not frozen machine inventories. You can add
or replace tables for new retrievals without generating or updating a global
manifest. Use a new output directory when running with changed data.

Each run's `provenance.json` records physical-input hashes, including the selected
molecular cross-section files. Currently CIA provenance includes all `.cia`
files in the configured CIA directory, not only the selected pairs. Retain the
original files to reproduce that run: hashes identify and verify content but
cannot recover it.

Post-processing checks the saved physical-input hashes and rejects changed
inputs. Preserve historical provenance rather than editing it to accept
replacement tables. See [results and provenance](results.md) for saved outputs.
