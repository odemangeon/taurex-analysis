"""Shared observations and conditional albedo workflow regression tests."""
import csv
import json
from pathlib import Path

import numpy as np
import pytest
from matplotlib.figure import Figure

from taurex_analysis.cli import main
from taurex_analysis.postprocess.eclipse_predictions_cli import read_comparison, read_observations
from taurex_analysis.postprocess.optical import constraint_result, convert
from tests.test_eclipse_prediction_comparison import setup_config


def observations(tmp_path, kind='interval'):
    path, config = setup_config(tmp_path)
    constraints = tmp_path/'constraints.csv'
    constraints.write_text('band,kind,depth_ppm,sigma_ppm,probability,label,delta_lower_ppm,delta_upper_ppm,interval_type,reference\n'
                           + f'CUSTOM,{kind},30,4,.68,68% HPD,-7,4,HPD,test\n')
    config.update(observational_constraints='constraints.csv', geometry='geometry.json', prediction_component='thermal')
    path.write_text(json.dumps(config))
    (tmp_path/'geometry.json').write_text(json.dumps({'rp_over_a': .01}))
    return path, config


def test_conditional_albedo_math():
    assert convert(5, 10, .01) == pytest.approx(-.05)
    obs = dict(band='CUSTOM', kind='interval', label='68%', probability=.68,
               reference='test', depth=30, lower=23, upper=34)
    row = constraint_result(obs, [5, 10, 15], .01)
    np.testing.assert_allclose([row['ag_center'], row['ag_lower'], row['ag_upper']], [.2, .13, .24])
    np.testing.assert_allclose([row['ag_upper_at_thermal_p84'], row['ag_upper_at_thermal_p16']], [.19, .29])


@pytest.mark.parametrize('kind', ['interval', 'measurement', 'upper_limit', 'hpd_upper_endpoint'])
def test_ag_end_to_end(tmp_path, monkeypatch, kind):
    path, config = observations(tmp_path, kind)
    config['datasets'].append(dict(name='Second dataset', models=[dict(model='model', results='results')]))
    path.write_text(json.dumps(config))
    figures = []
    original = Figure.savefig
    def capture(fig, *args, **kwargs):
        figures.append(fig)
        return original(fig, *args, **kwargs)
    monkeypatch.setattr(Figure, 'savefig', capture)
    monkeypatch.chdir(tmp_path.parent)
    out = tmp_path/'ag'
    main(['compare-ag', '--config', str(path), '--output', str(out)])
    with (out/'albedo_constraints.csv').open() as handle:
        rows = list(csv.DictReader(handle))
    assert {r['dataset'] for r in rows} == {'Dataset', 'Second dataset'}
    assert float(rows[0]['ag_upper']) == pytest.approx(((34 if kind in ('measurement', 'interval') else 30)-3) * .01)
    assert (out/'ag_comparison_CUSTOM.png').stat().st_size > 1000
    assert (out/'ag_comparison_CUSTOM.pdf').is_file()
    assert (out/'albedo_constraints.md').is_file()
    assert not list(out.glob('*thermal*'))
    ax = figures[0].axes[0]
    assert len(figures[0].axes) == 1
    assert ax.get_yticklabels()[1].get_text() == 'Second dataset'
    provenance = json.loads((out/'provenance.json').read_text())
    assert provenance['prediction_component'] == 'thermal'
    assert str(tmp_path/'constraints.csv') in provenance['inputs']
    if kind == 'hpd_upper_endpoint':
        assert rows[0]['ag_lower'] == ''
        assert any(line.get_marker() == '<' and line.get_fillstyle() == 'none' for line in ax.lines)
        assert 'HPD upper endpoint' in (out/'albedo_constraints.md').read_text()


def test_ag_requires_thermal_assumption_and_valid_geometry(tmp_path):
    path, config = observations(tmp_path)
    del config['prediction_component']
    path.write_text(json.dumps(config))
    args = ['compare-ag', '--config', str(path), '--output', str(tmp_path/'out')]
    with pytest.raises(SystemExit):
        main(args)
    (tmp_path/'geometry.json').write_text('{"rp_over_a": 1}')
    with pytest.raises(ValueError, match='between zero and one'):
        main(args + ['--assume-thermal-only'])
    config['prediction_component'] = 'total'
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match='exclude reflected light'):
        main(args + ['--assume-thermal-only'])


@pytest.mark.parametrize('layout', ['intervals', 'ridges', 'overlay'])
@pytest.mark.parametrize('kind', ['interval', 'measurement', 'upper_limit', 'hpd_upper_endpoint'])
def test_observations_visible_in_all_layouts(tmp_path, monkeypatch, layout, kind):
    from taurex_analysis.plotting.eclipse_predictions import plot_comparison
    path, config = observations(tmp_path, kind)
    config, predictions, refs, _ = read_comparison(path)
    obs, _ = read_observations(path, config)
    figures = []
    monkeypatch.setattr(Figure, 'savefig', lambda fig, *a, **k: figures.append(fig))
    style = {} if layout == 'intervals' else dict(display='posterior', posterior_layout=layout)
    posterior = {('Dataset', 'model', 'CUSTOM'): (np.linspace(1, 5, 30), np.ones(30)/30)}
    plot_comparison(config, predictions, refs, style, tmp_path, posteriors=posterior, observations=obs)
    ax = figures[0].axes[0]
    assert ax.get_xlim()[1] > (42 if kind == 'measurement' else 34 if kind == 'interval' else 30)
    labels = [t.get_text() for t in figures[0].legends[0].get_texts()]
    assert any('observed' in label for label in labels)
    if kind == 'hpd_upper_endpoint':
        assert any('HPD upper endpoint' in label for label in labels)
        assert not any('upper limit' in label for label in labels)
    style['xlim'] = {'CUSTOM': [0, 10]}
    plot_comparison(config, predictions, refs, style, tmp_path, posteriors=posterior, observations=obs)
    assert figures[-1].axes[0].get_xlim() == (0, 10)


def test_constraint_override_and_missing_band(tmp_path):
    path, config = observations(tmp_path)
    override = tmp_path/'other.csv'
    override.write_text('band,kind,depth_ppm,sigma_ppm,label,reference\nOTHER,measurement,10,2,test,test\n')
    with pytest.raises(ValueError, match='No observational constraints match'):
        read_observations(path, config, override)
    with pytest.raises(ValueError, match='Missing constraints'):
        read_observations(path, config, override, required=True)
    config['bands'] = ['OTHER']
    assert read_observations(path, config, override)[0][0]['depth'] == 10


def test_observation_cli_provenance(tmp_path):
    path, _ = observations(tmp_path)
    out = tmp_path/'eclipse'
    main(['compare-eclipse-predictions', '--config', str(path), '--output', str(out)])
    provenance = json.loads((out/'provenance.json').read_text())
    assert provenance['observations'][0]['lower'] == 23
    assert str(tmp_path/'constraints.csv') in provenance['inputs']


def test_overlay_full_range_includes_later_datasets(tmp_path, monkeypatch):
    from taurex_analysis.plotting.eclipse_predictions import plot_comparison
    path, config = observations(tmp_path)
    config, predictions, refs, _ = read_comparison(path)
    obs, _ = read_observations(path, config)
    config['datasets'].append(dict(name='Distant', models=[dict(model='model')]))
    predictions['Distant', 'model', 'CUSTOM'] = [100, 110, 120, 130, 140]
    posterior = {('Dataset', 'model', 'CUSTOM'): (np.linspace(1, 5, 30), np.ones(30)/30),
                 ('Distant', 'model', 'CUSTOM'): (np.linspace(100, 140, 30), np.ones(30)/30)}
    figures = []
    monkeypatch.setattr(Figure, 'savefig', lambda fig, *a, **k: figures.append(fig))
    plot_comparison(config, predictions, refs,
                    dict(display='posterior', posterior_layout='overlay', posterior_range='full'),
                    tmp_path, posteriors=posterior, observations=obs)
    assert figures[0].axes[0].get_xlim()[1] > 140
    assert figures[0].axes[0].get_xlim() == figures[0].axes[1].get_xlim()


def test_ag_combined_band_geometry_style_and_negative_values(tmp_path, monkeypatch):
    path, config = observations(tmp_path)
    with (tmp_path/'results/band_predictions.csv').open('a') as handle:
        handle.write('SECOND,90,95,100,105,110\n')
    with (tmp_path/'constraints.csv').open('a') as handle:
        handle.write('SECOND,interval,30,4,.68,68% HPD,-7,4,HPD,test\n')
    config['bands'].append('SECOND')
    path.write_text(json.dumps(config))
    (tmp_path/'geometry.json').write_text(json.dumps(dict(bands={
        'CUSTOM': dict(rp_over_a=.01),
        'SECOND': dict(radius_ratio=dict(value=.1), a_over_rstar=dict(value=5))})))
    style = tmp_path/'style.json'
    style.write_text(json.dumps(dict(combine_bands=True, models={'model': dict(color='#123456', label='Shared label')},
                                    xlim={'SECOND': [0, 100]}, ag_xlim={'CUSTOM': [-.1, .5]})))
    figures = []
    monkeypatch.setattr(Figure, 'savefig', lambda fig, *a, **k: figures.append(fig))
    out = tmp_path/'ag'
    main(['compare-ag', '--config', str(path), '--plot-config', str(style), '--output', str(out)])
    left, right = figures[0].axes
    assert left.get_xlim() == (-.1, .5)
    assert right.get_xlim()[0] < -.175
    assert right.lines[0].get_xdata()[0] == pytest.approx(-.175)
    assert right.lines[0].get_color() == '#123456'
    assert left.get_ylim() == right.get_ylim()
    assert any(t.get_text() == 'Shared label' for t in figures[0].legends[0].get_texts())
    provenance = json.loads((out/'provenance.json').read_text())
    assert provenance['rp_over_a'] == {'CUSTOM': .01, 'SECOND': .02}
