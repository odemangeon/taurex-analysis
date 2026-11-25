# Comparisons


```bash
python -m taurex_analysis predictive RUN_DIRECTORY \
  --bands TESS CHEOPS --prior-draws 5000 --output PREDICTIVE_DIRECTORY
python -m taurex_analysis predictive --output PREDICTIVE_DIRECTORY --replot

python -m taurex_analysis compare-optical \
  --plot-config MODEL_LIST.json --constraints CONSTRAINTS.csv \
  --geometry GEOMETRY.json --output COMPARISON_DIRECTORY
```

Predictive comparisons use the saved priors and weighted posterior through the
same model. Optical comparisons retain their conditional interpretation;
see the existing HD149026b analysis notes.
Historical script names supply their existing HD149026b defaults.
