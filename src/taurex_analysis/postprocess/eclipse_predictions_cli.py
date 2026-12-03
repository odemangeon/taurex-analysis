"""Compare saved eclipse predictions, grouped by retrieval dataset."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

import numpy as np

KEYS = ('p0_15_ppm', 'p16_ppm', 'median_ppm', 'p84_ppm', 'p99_85_ppm')


def interval(row, context):
    """Validate and extract the five ordered eclipse-depth percentiles.

    Args:
        row: Mapping of percentile column names in KEYS to numeric ppm values.
        context: Source description included in validation errors.

    Returns:
        List of p0.15, p16, median, p84, and p99.85 depths in ppm.

    Raises:
        ValueError: Percentiles are missing, nonfinite, negative, or unordered."""
    try:
        values = np.array([float(row[key]) for key in KEYS])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f'{context}: requires all five eclipse percentiles {KEYS}; '
                         'regenerate band predictions if tails are missing') from exc
    if not np.all(np.isfinite(values)) or values[0] < 0 or np.any(np.diff(values) < 0):
        raise ValueError(f'{context}: percentiles must be finite, nonnegative and ordered')
    return values.tolist()


def read_comparison(path):
    """Load dataset selections, saved eclipse intervals, and reference definitions.

    Args:
        path: Comparison JSON path; relative result paths resolve from its folder.

    Returns:
        Tuple (config, predictions, references, inputs). Predictions maps
        (dataset, model, band) to five percentile depths in ppm. References maps
        bands to values and labels. Inputs lists paths read for provenance.

    Raises:
        ValueError: Configuration, band selection, intervals, or references are invalid.
        FileNotFoundError: A configuration or prediction CSV is missing."""
    path = Path(path).resolve()
    config = json.loads(path.read_text())
    bands = config.get('bands', [])
    if not bands or any(not isinstance(b, str) or not re.fullmatch(r'[\w.+-]+', b) for b in bands) or len(set(bands)) != len(bands):
        raise ValueError('bands must be a nonempty list of unique band names')
    groups = config.get('datasets', [])
    if not groups:
        raise ValueError('datasets must be nonempty')
    predictions, inputs, seen = {}, [path], set()
    for group in groups:
        name = group.get('name')
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError('Dataset names must be nonempty and unique')
        seen.add(name)
        models = group.get('models', [])
        if not models:
            raise ValueError(f'{name}: models must be nonempty')
        ids = set()
        for model in models:
            identifier = model.get('model')
            if not isinstance(identifier, str) or not identifier.strip() or identifier in ids:
                raise ValueError(f'{name}: model IDs must be nonempty and unique')
            ids.add(identifier)
            folder = Path(model['results']).expanduser()
            source = (path.parent / folder / 'band_predictions.csv').resolve()
            inputs.append(source)
            with source.open() as handle:
                rows = list(csv.DictReader(handle))
            for band in bands:
                matches = [r for r in rows if r.get('band') == band]
                if len(matches) != 1:
                    raise ValueError(f'{source}: expected exactly one {band} prediction; available bands: '
                                     f'{[r.get("band") for r in rows]}')
                predictions[name, identifier, band] = interval(matches[0], f'{source}: {band}')
    references = {}
    for band, reference in config.get('references', {}).items():
        if band not in bands:
            raise ValueError(f'Reference band {band} is not selected')
        if 'dataset' in reference or 'model' in reference:
            key = (reference.get('dataset'), reference.get('model'), band)
            if key not in predictions:
                raise ValueError(f'Reference {key} does not identify a configured prediction')
            values = predictions[key]
        else:
            values = interval(reference, f'{band} reference')
        references[band] = dict(values=values, label=reference.get('label', 'Reference'))
    return config, predictions, references, inputs


def read_posteriors(path, config):
    """Load saved eclipse-depth draws and their matching posterior weights.

    Args:
        path: Comparison JSON path used to resolve relative result folders.
        config: Validated configuration containing datasets, models, and bands.

    Returns:
        Tuple (posteriors, inputs). Posteriors maps (dataset, model, band) to
        (depths_ppm, normalized_weights) arrays with zero-weight draws removed.
        Inputs lists the posterior archive paths read for provenance.

    Raises:
        FileNotFoundError: A required band_posterior.npz archive is missing.
        ValueError: Band dimensions, samples, or weights are invalid."""
    from .bands import band_quantiles
    posteriors, inputs = {}, []
    for group in config['datasets']:
        for model in group['models']:
            source = (Path(path).resolve().parent / Path(model['results']).expanduser()
                      / 'band_posterior.npz').resolve()
            if not source.is_file():
                raise FileNotFoundError(f'{source}: posterior mode requires band_posterior.npz; '
                                        'regenerate postprocessing from the saved retrieval')
            inputs.append(source)
            with np.load(source, allow_pickle=False) as saved:
                bands = saved['bands'].tolist()
                depths, weights = saved['depths_ppm'], saved['weights']
                if len(set(bands)) != len(bands) or depths.ndim != 2 or depths.shape[1] != len(bands):
                    raise ValueError(f'{source}: invalid band dimensions or duplicate bands')
                band_quantiles(depths, weights)  # Validate samples and matching weights.
                keep = weights > 0
                weights = weights[keep] / weights[keep].sum()
                for band in config['bands']:
                    if band not in bands:
                        raise ValueError(f'{source}: missing {band} posterior')
                    posteriors[group['name'], model['model'], band] = (
                        depths[keep, bands.index(band)], weights)
    return posteriors, inputs


def read_observations(path, config, override=None, *, required=False):
    """Resolve shared observation inputs relative to config, or a CLI override."""
    from .optical import read_constraints
    source = override
    if source is None and config.get('observational_constraints'):
        source = Path(path).resolve().parent / Path(config['observational_constraints']).expanduser()
    if source is None:
        if required:
            raise ValueError('Supply --constraints or observational_constraints in the config')
        return [], []
    source = Path(source).resolve()
    observations = read_constraints(source)
    selected = [r for r in observations if r['band'] in config['bands']]
    if required:
        missing = set(config['bands']) - {r['band'] for r in selected}
        if missing:
            raise ValueError(f'Missing constraints for {sorted(missing)}')
    elif not selected:
        raise ValueError('No observational constraints match the selected bands')
    return selected, [source]


def main(argv=None):
    """Run the eclipse prediction comparison command and write figures and summaries.

    Args:
        argv: Command-line argument strings, or None to read sys.argv.

    Returns:
        None. Writes PNG/PDF figures, eclipse_predictions.csv, and provenance.json
        to the requested output directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True, help='Dataset/result/band/reference JSON')
    parser.add_argument('--plot-config', type=Path, help='Optional model colors and layout JSON')
    parser.add_argument('--constraints', type=Path, help='Observed eclipse constraints CSV; overrides config')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    config, predictions, references, inputs = read_comparison(args.config)
    observations, observation_inputs = read_observations(args.config, config, args.constraints)
    inputs.extend(observation_inputs)
    style = json.loads(args.plot_config.read_text()) if args.plot_config else {}
    if args.plot_config:
        inputs.append(args.plot_config)
    mode = style.get('display', 'intervals')
    if mode not in ('intervals', 'posterior'):
        raise ValueError('display must be intervals or posterior')
    posteriors = None
    if mode == 'posterior':
        posteriors, posterior_inputs = read_posteriors(args.config, config)
        inputs.extend(posterior_inputs)
    from taurex_analysis.plotting.eclipse_predictions import plot_comparison
    args.output.mkdir(parents=True, exist_ok=True)
    plot_comparison(config, predictions, references, style, args.output, posteriors=posteriors, observations=observations)
    with (args.output / 'eclipse_predictions.csv').open('w', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['dataset', 'model', 'band', *KEYS])
        for key, values in predictions.items():
            writer.writerow([*key, *values])
    provenance = dict(observations=observations, display=mode, posterior_method=('Weighted Gaussian KDE, Scott bandwidth times kde_bandwidth; '
                      'reflection at zero; unit peak per curve' if mode == 'posterior' else None), config=config, plot_config=style, references=references,
                      intervals='Equal-tailed 68% (p16–p84) and 99.7% (p0.15–p99.85)',
                      inputs={str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
    (args.output / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
    print(f'Wrote eclipse comparison to {args.output}')


if __name__ == '__main__':
    main()
