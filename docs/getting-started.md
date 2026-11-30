# Getting started

## Install the code

Obtain a clone or source export of this repository and open a terminal at its
root. Use Python 3.10 or newer. Activate your scientific Python environment:

```bash
source /path/to/your/environment/bin/activate
```

For a new environment and the blackbody example below:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[retrieval,plotting,preparation]'
```

The editable installation uses the source tree, so edits take effect without
reinstalling. If dependencies are already installed in a compatible environment,
you can instead use `python -m pip install --no-deps -e .`, or expose the source
without installing this package:

```bash
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
```

The export does not install dependencies. The package declares core dependencies
and optional `retrieval`, `plotting`, `preparation`, and `test` groups in
`pyproject.toml`. Atmospheric models additionally require a compatible FastChem
installation and its TauREx integration. The blackbody example does not use them.
With an installed package, `taurex-analysis` is equivalent to
`python -m taurex_analysis`.

## Obtain the input data

- **Opacity tables:** atmospheric runs require separately downloaded molecular
  cross-sections and CIA tables. Follow [external opacity data](external-data.md)
  to obtain compatible tables and configure their locations. Skip this for the
  blackbody example.
- **Instrument responses:** the reference bundle is included in the repository under
  `resources/responses/`; no additional download is needed for this example. For
  other instruments, obtain their response data and follow [response library](responses.md).
- **Stellar spectrum and measurements:** the example includes prepared inputs.
  For your own target, follow [a new planet from scratch](new-planet.md).

## Run the included HD149026b example

`planets/HD149026b_example/` is a repository-tracked, self-contained set of planet
inputs and configurations that references the repository response bundle. It fits
a blackbody to the five Spitzer measurements and adds CHEOPS/TESS predictions.
It needs no personal filesystem paths, legacy planet folders or preparation run.
The supplied stellar spectrum and response approximations are described in the
[input stellar spectrum](stellar-spectrum.md) and [response catalog](response-catalog.md).

Run all commands from the repository root. First check the initial model:

```bash
python -m taurex_analysis retrieve \
  planets/HD149026b_example/experiments/blackbody_fullSpitzer.json \
  --output runs/HD149026b_example/check01 --check
```

This evaluates the model without sampling; it is not a convergence test.

### Run the three stages separately

```bash
python -m taurex_analysis retrieve \
  planets/HD149026b_example/experiments/blackbody_fullSpitzer.json \
  --output runs/HD149026b_example/run01

python -m taurex_analysis postprocess runs/HD149026b_example/run01 \
  --config planets/HD149026b_example/analyses/default.json \
  --output analyses/HD149026b_example/v01

python -m taurex_analysis plot analyses/HD149026b_example/v01 \
  --config planets/HD149026b_example/plots/default.json
```

The last command writes figures under `analyses/HD149026b_example/v01/figures/`.
See [results and provenance](results.md) for the saved products and
[plot configuration](plotting.md) for response colors.

### Run everything in one command

As an alternative to the three commands above:

```bash
python -m taurex_analysis run \
  planets/HD149026b_example/experiments/blackbody_fullSpitzer.json \
  --analysis-config planets/HD149026b_example/analyses/default.json \
  --plot-config planets/HD149026b_example/plots/default.json \
  --output runs/HD149026b_example/all01
```

Retrieval products go in `all01/`, derived products in `all01/analysis/`, and
figures in `all01/analysis/figures/`. Each stage starts after the previous one
succeeds. If a later stage fails, use the separate commands to resume without
repeating sampling.

Retrieval and post-processing output directories must be new or empty. Choose
new names when repeating the example. Replotting replaces figures and does not
require sampling or model evaluation. Add `--smoke` to `run` or `retrieve` for a
short software test; its coarse results are explicitly marked as unsuitable for
scientific interpretation. A full run still requires a convergence assessment.
