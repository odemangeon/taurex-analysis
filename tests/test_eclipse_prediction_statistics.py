import csv
import json

import numpy as np
import pytest

from taurex_analysis.postprocess.eclipse_prediction_statistics import compare, observational_scales, posterior_summary


def fixture_data():
    config = dict(bands=['B'], datasets=[dict(name='D', models=[dict(model='ref'), dict(model='shift')])],
                  references={'B': dict(dataset='D', model='ref')})
    x = np.array([1., 2., 3.])
    w = np.array([.2, .3, .5])
    return config, {('D', 'ref', 'B'): (x, w), ('D', 'shift', 'B'): (x+4, w)}


def test_weighted_shift_and_self_metrics():
    config, posteriors = fixture_data()
    rows = compare(config, posteriors, {'B': dict(value_ppm=2., kind='hpd_68_half_width', probability=.68, reference='test')})
    median, std = posterior_summary(*posteriors['D', 'ref', 'B'])
    assert std == pytest.approx(np.sqrt(.61))
    assert median == pytest.approx(2.375)
    assert rows[0]['delta_median_ppm'] == 0
    assert rows[0]['wasserstein_ppm'] == 0
    assert rows[0]['standardized_offset'] == 0
    assert rows[1]['delta_median_ppm'] == pytest.approx(4)
    assert rows[1]['wasserstein_ppm'] == pytest.approx(4)
    assert rows[1]['standardized_offset'] == pytest.approx(4/np.sqrt(2*.61))
    assert rows[1]['r_obs'] == pytest.approx(2)


def test_wasserstein_uses_weights_and_shape():
    config, posteriors = fixture_data()
    posteriors['D', 'ref', 'B'] = (np.array([0., 10.]), np.array([.9, .1]))
    posteriors['D', 'shift', 'B'] = (np.array([0., 10.]), np.array([.1, .9]))
    rows = compare(config, posteriors, {})
    assert rows[1]['wasserstein_ppm'] == pytest.approx(8)
    assert rows[1]['r_obs'] is None
    posteriors['D', 'ref', 'B'] = (np.array([1., 2., 3.]), np.ones(3))
    posteriors['D', 'shift', 'B'] = (np.array([0., 2., 4.]), np.ones(3))
    row = compare(config, posteriors, {})[1]
    assert row['delta_median_ppm'] == 0
    assert row['wasserstein_ppm'] == pytest.approx(2/3)


def test_point_masses_and_missing_reference():
    config, posteriors = fixture_data()
    posteriors = {key: (np.array([float(i)]), np.ones(1)) for i, key in enumerate(posteriors)}
    rows = compare(config, posteriors, {})
    assert rows[1]['standardized_offset'] is None
    assert rows[1]['standardized_offset_status'] == 'zero_combined_width'
    assert rows[1]['wasserstein_ppm'] == 1
    config['references'] = {}
    with pytest.raises(ValueError, match='reference'):
        compare(config, posteriors, {})


def write_constraints(path, lower=-5., upper=3.):
    fields = ['band', 'kind', 'probability', 'interval_type', 'delta_lower_ppm', 'delta_upper_ppm', 'depth_ppm', 'reference']
    with path.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerow(dict(band='B', kind='interval', probability=.68, interval_type='HPD', delta_lower_ppm=lower, delta_upper_ppm=upper))
        for band in ['B', 'C']:
            writer.writerow(dict(band=band, kind='hpd_upper_endpoint', probability=.997, depth_ppm=24))


def test_observational_scale_selection(tmp_path):
    path = tmp_path/'constraints.csv'
    write_constraints(path)
    scales = observational_scales(path, ['B', 'C', 'D'])
    assert scales['B']['value_ppm'] == 4
    assert scales['B']['kind'] == 'hpd_68_half_width'
    assert scales['C']['value_ppm'] == 24  # Never divide by three.
    assert scales['C']['kind'] == 'hpd_997_upper_endpoint'
    assert 'D' not in scales
    write_constraints(path, lower=1)
    with pytest.raises(ValueError, match='offsets'):
        observational_scales(path, ['B'])


def test_cli_exports_and_heatmaps(tmp_path, monkeypatch):
    from taurex_analysis.cli import main
    from taurex_analysis.postprocess.bands import write_band_predictions
    config, posteriors = fixture_data()
    for entry in config['datasets'][0]['models']:
        folder = tmp_path/entry['model']
        folder.mkdir()
        values, weights = posteriors['D', entry['model'], 'B']
        write_band_predictions(folder, ['B'], values[:, None], weights)
        entry['results'] = entry['model']
    config['datasets'].append(dict(name='Sparse dataset', models=[dict(model='ref', results='ref')]))
    config['comparison_statistics'] = dict(observational_constraints='constraints.csv')
    path = tmp_path/'config.json'
    path.write_text(json.dumps(config))
    write_constraints(tmp_path/'constraints.csv')
    monkeypatch.chdir(tmp_path.parent)
    output = tmp_path/'stats'
    main(['compare-eclipse-predictions-stats', '--config', str(path), '--output', str(output)])
    assert len(list(output.glob('heatmap_*.png'))) == 4
    assert len(list(output.glob('heatmap_*.pdf'))) == 4
    report = json.loads((output/'eclipse_prediction_comparison_metrics.json').read_text())
    assert report['comparisons'][1]['r_obs'] == pytest.approx(1)
    provenance = json.loads((output/'provenance.json').read_text())
    assert str(tmp_path/'constraints.csv') in provenance['inputs']
    assert str(tmp_path/'ref/band_posterior.npz') in provenance['inputs']
