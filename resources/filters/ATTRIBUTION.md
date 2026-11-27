# Filter bundle catalog and attribution

## Reference bundle: responses-ba0a74ab22aaad5d

Location: `resources/filters/responses-ba0a74ab22aaad5d/`.

| Response names | Contents and preparation |
| --- | --- |
| `IRAC1`, `IRAC2`, `IRAC3`, `IRAC4` | Spitzer 080924 subarray responses, electrons per incident photon. |
| `IRS16` | IRS Blue Peak-Up response, nominal 2.0 V; negative values clipped to zero and long-wavelength tail discarded at 20 µm with an inserted zero endpoint. These are project-owner-approved approximations. |
| `CHEOPS` | ESA passband including optical throughput and quantum efficiency. |
| `TESS` | NASA v2.0 response; photon convention confirmed by the project owner with the TESS team. |
| `NIRCAM-F322W2`, `NIRCAM-F444W` | NRCA5 May 2024 system throughput multiplied by module A first-order grism throughput; prepared coverage 2.35–4.01 and 3.89–5.03 µm respectively. |

All nine responses use photon counting (`detector_type: 1`). CSVs contain
unweighted responses; integration applies wavelength weighting once. The NIRCam
preparation uses linear interpolation, with extrapolation at required edges;
observation bin boundaries are included in the prepared grid. Bin definitions
remain planet-specific and are not part of this bundle.

The bundle includes nine response CSVs, seven XML metadata files (for the
non-NIRCam responses), and ten original source tables under `source_files/`.
Its `library.json` records exact file hashes and detailed preparation metadata.
Add a new catalog entry when publishing another bundle; do not overwrite an
existing version used by saved retrievals.

## Sources and attribution

The versioned bundle preserves the original source files and derived responses
byte for byte. `library.json` records hashes, source URLs where available,
detector conventions, interpolation, clipping, and wavelength coverage.
These third-party scientific data are not relicensed by the project.

- Spitzer IRAC/IRS: NASA/IPAC IRSA. Public IRSA data generally have no usage
  restrictions; cite the mission/data products and acknowledge IRSA.
  https://irsa.ipac.caltech.edu/data_use_terms.html
  https://irsa.ipac.caltech.edu/ack.html
- NIRCam: supplied NRCA5 system throughput and grism tables; retain the source
  filenames and acknowledge the instrument team and originating archive.
  STScI's general content policy requests NASA/STScI attribution, with exceptions
  for third-party content: https://www.stsci.edu/copyright
- TESS: NASA/HEASARC response table; source URL is retained in `library.json`.
- CHEOPS: ESA CHEOPS passband; source URL is retained in `library.json`.

A blanket redistribution license for the supplied CHEOPS, TESS, and NIRCam
files was not established from their local metadata. This source inventory is
not a claim that all files share the same license. Confirm product-specific
terms with their providers before public distribution if necessary. 
