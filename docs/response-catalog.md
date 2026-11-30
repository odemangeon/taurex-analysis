# Tracked response libraries

This page is the human-readable catalog of the response bundles selected for
inclusion in the repository. It identifies the reference bundle and records
source acknowledgements and scientifically relevant preparation choices.
Each bundle's `library.json` is the authoritative record of its response names,
conventions and file hashes. Preparation metadata, when included, provides
additional provenance; scientifically relevant choices are summarized below.

The repository keeps one reference bundle, intended to be the most complete
and up-to-date collection, and as few additional bundles as needed for specific
project analyses. Local bundles need not be listed or committed. The selections
are controlled by the allowlist in `.gitignore`; publishing a bundle does not
automatically select it for tracking or make it the reference.

For creation and publication instructions, see [Instrument responses](responses.md).


## Reference bundle: responses-d481bfb849fbaf50

Location: `resources/responses/responses-d481bfb849fbaf50/`.

This is the reference library for new analyses.

| Response names | Contents and preparation |
| --- | --- |
| `IRAC1`, `IRAC2`, `IRAC3`, `IRAC4` | Spitzer 080924 subarray responses, electrons per incident photon. |
| `IRS16` | IRS Blue Peak-Up response, nominal 2.0 V; negative values clipped to zero and long-wavelength tail discarded at 20 µm with an inserted zero endpoint. These are project-owner-approved approximations. |
| `CHEOPS` | ESA passband including optical throughput and quantum efficiency. |
| `TESS` | NASA v2.0 response; photon convention confirmed by the project owner with the TESS team. |
| `NIRCAM-F322W2`, `NIRCAM-F444W` | NRCA5 May 2024 system throughput multiplied by module A first-order grism throughput; prepared coverage 2.35–4.01 and 3.89–5.03 µm respectively. |
| `WIRCAM-CH4off` | CFHT CH4-off filter transmission × WIRCam optics × Mauna Kea atmosphere × constant primary-mirror reflectivity × constant detector QE; prepared coverage 1.5092–1.6680 µm. |

All ten responses use photon counting (`response_type: "photon"`). CSVs contain
unweighted responses; integration applies wavelength weighting once. The NIRCam
preparation uses linear interpolation, with extrapolation at required edges;
observation bin boundaries are included in the prepared grid. Bin definitions
remain planet-specific and are not part of this bundle.

The WIRCam response uses `cfh8204.dat` (nanometres, percent transmission),
the `Total` column of `WIRCamOpticsResponseCurve.xls` (micrometres, fractional
transmission), and `mktrans_zm_16_15.dat` (micrometres, fractional transmission).
The atmosphere model uses airmass 1.5 and precipitable water vapour 1.6 mm.
The curves are linearly interpolated onto the union of their wavelengths within
the filter scan, preserving the fine atmospheric sampling. At the nominal
CH4-off centre of 1.580 µm, piecewise linear interpolation of CFHT's Y/J/H/Ks
mirror values gives 0.9373015873; linear interpolation of the J/Ks detector QE
values gives 0.7795061590. Their product, 0.7306323602, multiplies the three
wavelength-dependent curves without normalization.

Tip-tilt plate transmission is not included. The filter scan's nonzero endpoints
are preserved; unmeasured wings are unknown, and the response should be used
only within its tabulated range. CFHT quotes detector QE uncertainties as high
as 15%.

Consult this bundle's `library.json` for the exact inventory and file hashes.
Its `preparation_metadata` section is empty; the preparation description above
records the construction of the supplied response rather than metadata
preserved by publication.

## Retained bundle: responses-51a4ad80990db25b

Location: `resources/responses/responses-51a4ad80990db25b/`.

This previous reference contains the nine responses listed above other than
`WIRCAM-CH4off`. It remains selected for tracking because the retained
`HD149026b_example` experiment uses it. Keep that version available to reproduce
the example and saved analyses that refer to it.

## Maintaining the tracked collection

When adopting a new reference bundle, publish a new immutable version, update the allowlist in `.gitignore`, and update this page's reference entry and the relevant experiment configurations. 

Keep the previous version tracked only if it is still needed by a retained example or project analysis. Every additional tracked bundle should have a short entry here explaining why it is retained.
Do not overwrite published versions. Removing a bundle from the tracked set does not remove the need to preserve its files wherever saved runs rely on them. An ignore rule alone does not untrack files already committed to Git.

## Sources and attribution

The versioned bundle preserves the original source files and derived responses byte for byte. `library.json` records hashes and response conventions; source URLs and processing details may be recorded in preparation metadata when supplied. These third-party scientific data are not relicensed by the project.

- Spitzer IRAC/IRS: NASA/IPAC IRSA. Public IRSA data generally have no usage
  restrictions; cite the mission/data products and acknowledge IRSA.
  https://irsa.ipac.caltech.edu/data_use_terms.html
  https://irsa.ipac.caltech.edu/ack.html
- NIRCam: supplied NRCA5 system throughput and grism tables; retain the source
  filenames and acknowledge the instrument team and originating archive.
  STScI's general content policy requests NASA/STScI attribution, with exceptions
  for third-party content: https://www.stsci.edu/copyright
- TESS: NASA/HEASARC response table, version 2.0.
- CHEOPS: ESA CHEOPS passband.
- WIRCam: CFHT [filter characteristics and source curves](https://www.cfht.hawaii.edu/Instruments/Filters/wircam.html)
  and [throughput documentation and optics spreadsheet](https://www.cfht.hawaii.edu/Instruments/Imaging/WIRCam/WIRCamThroughput.html).
- Mauna Kea atmosphere: Gemini Observatory's
  [ATRAN transmission models](https://www2.gemini.edu/observing/telescopes-and-sites/sites),
  using `mktrans_zm_16_15.dat`. Cite Lord, S. D. (1992), NASA Technical
  Memorandum 103957, and acknowledge Gemini Observatory.

A blanket redistribution license for the supplied CHEOPS, TESS, and NIRCam files was not established from their local metadata.
This source inventory is not a claim that all files share the same license. Confirm product-specific terms with their providers before public distribution if necessary.
