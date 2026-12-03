"""Compare conditional geometric albedos from thermal-only eclipse predictions."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from .eclipse_predictions_cli import read_comparison, read_observations
from .optical import constraint_result, number

METHOD = ('Ag=(observed_ppm-thermal_median_ppm)*1e-6/(Rp/a)^2. '
          'Thermal-only predictions; fixed geometry; full-phase circular orbit. '
          'Conditional constraints, not marginalized albedo posteriors. Negative values retained. '
          'HPD probabilities are enclosed mass, not upper-endpoint quantiles. '
          'Endpoint sensitivity uses thermal p84 to p16, not an additional credible interval.')


def main(argv=None):
    """Write grouped albedo figures, conditional constraints, and provenance."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True, help='Shared dataset/model/band JSON')
    parser.add_argument('--plot-config', type=Path, help='Shared model colors and layout JSON')
    parser.add_argument('--constraints', type=Path, help='Override observational constraints CSV')
    parser.add_argument('--geometry', type=Path, help='Geometry JSON; overrides config geometry path')
    parser.add_argument('--assume-thermal-only', action='store_true',
                        help='Explicitly assert that predictions contain no reflected light')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    config, predictions, _, inputs = read_comparison(args.config)
    component = config.get('prediction_component')
    if component is not None and component != 'thermal':
        raise ValueError('compare-ag requires prediction_component: thermal; predictions must exclude reflected light')
    if not args.assume_thermal_only and component != 'thermal':
        parser.error('Set prediction_component to thermal in config or pass --assume-thermal-only')
    observations, observation_inputs = read_observations(args.config, config, args.constraints, required=True)
    inputs.extend(observation_inputs)
    geometry_path = args.geometry
    if geometry_path is None and config.get('geometry'):
        geometry_path = args.config.resolve().parent / Path(config['geometry']).expanduser()
    if geometry_path is None:
        parser.error('Supply --geometry or geometry in the config')
    geometry = json.loads(geometry_path.read_text())
    inputs.append(geometry_path)
    ratios = {}
    for band in config['bands']:
        value = geometry.get('bands', {}).get(band, geometry)
        if 'rp_over_a' in value:
            ratio = number(value['rp_over_a'], 'rp_over_a', positive=True)
        else:
            try:
                ratio = (number(value['radius_ratio']['value'], 'radius_ratio', positive=True)
                         / number(value['a_over_rstar']['value'], 'a_over_rstar', positive=True))
            except KeyError as exc:
                raise ValueError(f'{band}: supply rp_over_a or radius_ratio.value and a_over_rstar.value') from exc
        if not 0 < ratio < 1:
            raise ValueError(f'{band}: rp_over_a must be between zero and one')
        ratios[band] = ratio
    rows = []
    for (dataset, model, band), q in predictions.items():
        for obs in observations:
            if obs['band'] == band:
                rows.append(dict(dataset=dataset, model=model,
                                 **constraint_result(obs, q[1:4], ratios[band])))
    style = json.loads(args.plot_config.read_text()) if args.plot_config else {}
    if args.plot_config:
        inputs.append(args.plot_config)
    from taurex_analysis.plotting.ag import plot_comparison
    args.output.mkdir(parents=True, exist_ok=True)
    plot_comparison(config, rows, style, args.output)
    with (args.output/'albedo_constraints.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = ['# Conditional geometric albedo constraints', '', METHOD, '',
             '| Dataset | Model | Band | Constraint | Probability | Best albedo | Interval / upper endpoint | Endpoint sensitivity (thermal p84 to p16) |',
             '|---|---|---|---|---|---|---|---|']
    for row in rows:
        interval = (f"[{row['ag_lower']:.5f}, {row['ag_upper']:.5f}]" if row['ag_lower'] != '' else
                    f"{row['ag_upper']:.5f} ({'HPD upper endpoint' if row['kind'] == 'hpd_upper_endpoint' else 'upper limit'})")
        center = f"{row['ag_center']:.5f}" if row['ag_center'] != '' else '—'
        cells = [row['dataset'], row['model'], row['band'], row['label'], f"{row['probability']:.6f}",
                 center, interval, f"{row['ag_upper_at_thermal_p84']:.5f} to {row['ag_upper_at_thermal_p16']:.5f}"]
        lines.append('| ' + ' | '.join(str(c).replace('|', '\\|') for c in cells) + ' |')
    (args.output/'albedo_constraints.md').write_text('\n'.join(lines)+'\n')
    code = [Path(__file__), Path(__file__).with_name('optical.py'),
            Path(__file__).with_name('eclipse_predictions_cli.py'), Path(__file__).parents[1]/'plotting/ag.py']
    provenance = dict(config=config, plot_config=style, geometry=geometry, rp_over_a=ratios,
                      prediction_component='thermal', observations=observations, method=METHOD,
                      inputs={str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
                      code={str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in code})
    (args.output/'provenance.json').write_text(json.dumps(provenance, indent=2, allow_nan=False)+'\n')
    print(f'Wrote geometric albedo comparison to {args.output}')


if __name__ == '__main__':
    main()
