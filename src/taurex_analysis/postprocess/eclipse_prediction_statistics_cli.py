"""Quantify eclipse posterior differences and optionally render heatmaps."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from .eclipse_predictions_cli import read_comparison, read_posteriors
from .eclipse_prediction_statistics import compare, observational_scales

METHOD = {
    'delta_median_ppm': 'Weighted median(model) - weighted median(reference); ppm.',
    'standardized_offset': 'Delta median / sqrt(weighted variance(model) + weighted variance(reference)). '
                           'Descriptive separation, not a calibrated significance; no joint covariance assumed or estimated.',
    'posterior_std': 'sqrt(sum(w*(depth-weighted_mean)**2)), with weights summing to one; no sample-count correction.',
    'wasserstein_ppm': 'First Wasserstein distance between weighted empirical posteriors; ppm. No KDE or plotting truncation.',
    'r_obs': 'W1 / observational scale. Prefer (upper-lower)/2 for a 68% HPD interval; otherwise use the '
             '99.7% HPD upper endpoint itself, without division by three. Neither is asserted to be a standard deviation. '
             'Ratios using different scale kinds are not equivalent significance measures.',
    'undefined': 'Missing observational scales and zero combined posterior widths produce null JSON / blank CSV values.',
}


def main(argv=None):
    """Export eclipse comparison statistics and optionally render metric heatmaps.

    Args:
        argv: Command-line argument strings, or None to read sys.argv.

    Returns:
        None. Writes eclipse_prediction_comparison_metrics.csv and .json,
        provenance.json, and, unless --no-plots is selected, PNG/PDF heatmaps."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--constraints', type=Path, help='Override observational constraints CSV')
    parser.add_argument('--plot-config', type=Path, help='Model labels and optional heatmap styling')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--no-plots', action='store_true')
    args = parser.parse_args(argv)
    config, _, _, inputs = read_comparison(args.config)
    posteriors, posterior_inputs = read_posteriors(args.config, config)
    inputs.extend(posterior_inputs)
    constraints = args.constraints
    if constraints is None:
        configured = config.get('comparison_statistics', {}).get('observational_constraints')
        if configured:
            constraints = args.config.resolve().parent / Path(configured).expanduser()
    if constraints is not None:
        inputs.append(constraints)
    scales = observational_scales(constraints, config['bands'])
    rows = compare(config, posteriors, scales)
    style = json.loads(args.plot_config.read_text()) if args.plot_config else {}
    if args.plot_config:
        inputs.append(args.plot_config)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output/'eclipse_prediction_comparison_metrics.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report = dict(methods=METHOD, observational_scales=scales, comparisons=rows)
    (args.output/'eclipse_prediction_comparison_metrics.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    code = [Path(__file__), Path(__file__).with_name('eclipse_prediction_statistics.py'),
            Path(__file__).with_name('eclipse_predictions_cli.py'), Path(__file__).with_name('bands.py')]
    if not args.no_plots:
        from taurex_analysis.plotting.eclipse_prediction_statistics import plot_heatmaps
        plot_heatmaps(config, rows, style, args.output)
        code.append(Path(__file__).parents[1]/'plotting/eclipse_prediction_statistics.py')
    provenance = dict(config=config, plot_config=style, methods=METHOD, observational_scales=scales,
                      inputs={str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
                      code={str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in code})
    (args.output/'provenance.json').write_text(json.dumps(provenance, indent=2, allow_nan=False)+'\n')
    print(f'Wrote eclipse comparison statistics to {args.output}')


if __name__ == '__main__':
    main()
