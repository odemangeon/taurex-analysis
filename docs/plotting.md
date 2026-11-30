# Plot configuration


Plot settings are separate from post-processing settings:

```bash
python -m taurex_analysis plot ANALYSIS_DIRECTORY \
  --config planets/HD149026b_example/plots/default.json
```

Edit `response_colors` in this JSON file to assign Matplotlib color names or hex
colors to bands. Both eclipse and brightness-temperature plots use the mapping
for response curves, shading and response labels. Resolution is exact band ID,
then measurement group, then parent response, then a fallback palette. NIRCam
bin IDs inherit their parent response color unless overridden. Omitted config
uses automatic colors; the default JSON is not loaded automatically. Replotting
needs no retrieval or post-processing rerun. This setting does not recolor all
measurement or model markers.

