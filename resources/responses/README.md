# Instrument response libraries

This directory holds versioned instrument response bundles. The repository
tracks a deliberately small selection: one reference bundle, intended to be
the most complete and up-to-date collection, and only the additional bundles
needed for specific project analyses. Other bundles can remain local.

The allowlist in the repository's `.gitignore` defines this selection.
Publishing a bundle creates its versioned directory; it does not automatically
add it to Git or designate it as the reference. Published bundles are immutable.

Information is maintained in three places with distinct roles:

- Each bundle's `library.json` contains the authoritative machine-readable
  inventory, response conventions, hashes and preparation metadata.
- The [tracked-library catalog](../../docs/response-catalog.md) identifies the
  reference and other tracked bundles, explains their purpose, and records
  source acknowledgements and relevant scientific assumptions.
- The [Instrument responses guide](../../docs/responses.md) explains how to
  create, publish and use a new library.

Keep bundle descriptions in the catalog rather than repeating them here.
