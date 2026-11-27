"""Thermal-only comparison input and rendering checks."""
import csv
import json

import pytest

from taurex_analysis.postprocess.eclipse_predictions_cli import KEYS, main, read_comparison


def setup_config(tmp_path, band='CUSTOM'):
    folder = tmp_path / 'results'
    folder.mkdir()
    with (folder / 'band_predictions.csv').open('w', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['band', *KEYS])
        writer.writerow([band, 1, 2, 3, 4, 5])
    config = dict(bands=[band], datasets=[dict(name='Dataset', models=[dict(model='model', results='results')])],
                  references={band: dict(dataset='Dataset', model='model')})
    path = tmp_path / 'comparison.json'
    path.write_text(json.dumps(config))
    return path, config


def test_arbitrary_band_and_relative_paths_and_reference(tmp_path, monkeypatch):
    path, _ = setup_config(tmp_path)
    monkeypatch.chdir(tmp_path.parent)
    _, values, refs, _ = read_comparison(path)
    assert values['Dataset', 'model', 'CUSTOM'] == [1, 2, 3, 4, 5]
    assert refs['CUSTOM']['values'] == [1, 2, 3, 4, 5]
    output = tmp_path / 'plots'
    main(['--config', str(path), '--output', str(output)])
    assert (output / 'eclipse_predictions_CUSTOM.png').stat().st_size > 1000
    assert (output / 'eclipse_predictions_CUSTOM.pdf').is_file()
    assert (output / 'provenance.json').is_file()


def test_missing_band_fails(tmp_path):
    path, config = setup_config(tmp_path)
    config['bands'] = ['Kepler']
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match='expected exactly one Kepler'):
        read_comparison(path)


@pytest.mark.parametrize('values', [[1, 2, 3, 4, ''], [1, 2, 3, 4, 3], [1, 2, float('nan'), 4, 5]])
def test_invalid_intervals_fail(tmp_path, values):
    path, _ = setup_config(tmp_path)
    with (tmp_path / 'results/band_predictions.csv').open('w', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['band', *KEYS])
        writer.writerow(['CUSTOM', *values])
    with pytest.raises(ValueError, match='percentiles'):
        read_comparison(path)


def test_explicit_reference(tmp_path):
    path, config = setup_config(tmp_path)
    config['references']['CUSTOM'] = dict(zip(KEYS, [0, 1, 2, 3, 6]))
    path.write_text(json.dumps(config))
    assert read_comparison(path)[2]['CUSTOM']['values'] == [0, 1, 2, 3, 6]


def test_combined_bands_keep_independent_predictions_and_references(tmp_path, monkeypatch):
    from matplotlib.figure import Figure
    from taurex_analysis.plotting.eclipse_predictions import plot_comparison
    path, _ = setup_config(tmp_path)
    config, predictions, refs, _ = read_comparison(path)
    config['bands'].append('SECOND')
    predictions['Dataset', 'model', 'SECOND'] = [10, 20, 30, 40, 50]
    refs['SECOND'] = dict(values=[11, 21, 31, 41, 51], label='Other reference')
    figures = []
    original = Figure.savefig

    def capture(fig, *args, **kwargs):
        if fig not in figures:
            figures.append(fig)
        return original(fig, *args, **kwargs)

    monkeypatch.setattr(Figure, 'savefig', capture)
    plot_comparison(config, predictions, refs, {'combine_bands': True}, tmp_path)
    assert (tmp_path / 'eclipse_predictions_combined.png').is_file()
    assert (tmp_path / 'eclipse_predictions_combined.pdf').is_file()
    assert len(figures) == 1
    left, right = figures[0].axes
    assert left.get_ylim() == right.get_ylim()
    assert left.lines[0].get_xdata() == [3, 3]
    assert right.lines[0].get_xdata() == [31, 31]
    assert left.lines[1].get_xdata()[0] == 3
    assert right.lines[1].get_xdata()[0] == 30
    assert not left.spines['left'].get_visible()
    assert not right.spines['left'].get_visible()
    assert left.get_yticklabels()[0].get_text() == 'Dataset'


def test_posterior_loader_uses_saved_band_order_and_weights(tmp_path):
    import numpy as np
    from taurex_analysis.postprocess.eclipse_predictions_cli import read_posteriors
    path, config = setup_config(tmp_path)
    np.savez(tmp_path / 'results/band_posterior.npz', bands=['OTHER', 'CUSTOM'],
             depths_ppm=[[10, 1], [20, 2], [30, 3]], weights=[0, 1, 3])
    posterior, inputs = read_posteriors(path, config)
    values, weights = posterior['Dataset', 'model', 'CUSTOM']
    np.testing.assert_allclose(values, [2, 3])
    np.testing.assert_allclose(weights, [.25, .75])
    assert inputs == [tmp_path / 'results/band_posterior.npz']


def test_posterior_requires_samples(tmp_path):
    from taurex_analysis.postprocess.eclipse_predictions_cli import read_posteriors
    path, config = setup_config(tmp_path)
    with pytest.raises(FileNotFoundError, match='regenerate postprocessing'):
        read_posteriors(path, config)


def test_weighted_kde_and_zero_boundary():
    import numpy as np
    from taurex_analysis.plotting.eclipse_predictions import posterior_density
    values = np.r_[np.linspace(.01, .1, 20), np.linspace(3, 4, 20)]
    weights = np.r_[np.ones(20), np.ones(20) * .01]
    grid, density = posterior_density(values, weights)
    assert grid.min() == 0
    assert density.max() == pytest.approx(1)
    assert grid[np.argmax(density)] < .2
    assert np.all(np.isfinite(density)) and np.all(density >= 0)
    grid, density = posterior_density([2, 2], [.3, .7])
    np.testing.assert_array_equal(grid, [2])
    np.testing.assert_array_equal(density, [1])


def test_posterior_cli_outputs_and_provenance(tmp_path):
    import numpy as np
    path, _ = setup_config(tmp_path)
    np.savez(tmp_path / 'results/band_posterior.npz', bands=['CUSTOM'],
             depths_ppm=np.linspace(1, 5, 50)[:, None], weights=np.ones(50))
    style = tmp_path / 'style.json'
    style.write_text(json.dumps(dict(display='posterior', combine_bands=True)))
    output = tmp_path / 'output'
    main(['--config', str(path), '--plot-config', str(style), '--output', str(output)])
    assert (output / 'eclipse_predictions_combined_posterior.png').is_file()
    assert (output / 'eclipse_predictions_combined_posterior.pdf').is_file()
    provenance = json.loads((output / 'provenance.json').read_text())
    assert provenance['display'] == 'posterior'
    assert str(tmp_path / 'results/band_posterior.npz') in provenance['inputs']


def test_overlay_reference_is_a_single_dashed_density(tmp_path, monkeypatch):
    import numpy as np
    from matplotlib.figure import Figure
    from taurex_analysis.plotting.eclipse_predictions import plot_comparison, posterior_density
    path, _ = setup_config(tmp_path)
    config, predictions, refs, _ = read_comparison(path)
    config['datasets'][0]['models'].append(dict(model='other', results='results'))
    predictions['Dataset', 'other', 'CUSTOM'] = [1, 2, 3, 4, 5]
    values = np.linspace(1, 5, 40)
    weights = np.linspace(1, 4, 40)
    weights /= weights.sum()
    posteriors = {('Dataset', model, 'CUSTOM'): (values, weights) for model in ['model', 'other']}
    figures = []
    monkeypatch.setattr(Figure, 'savefig', lambda fig, *a, **k: figures.append(fig))
    style = dict(display='posterior', posterior_layout='overlay')
    plot_comparison(config, predictions, refs, style, tmp_path, posteriors=posteriors)
    ax = figures[0].axes[0]
    assert len(ax.lines) == 2  # Reference is not duplicated in its original color.
    reference = ax.lines[-1]
    assert reference.get_linestyle() == '--'
    grid, density = posterior_density(values, weights)
    np.testing.assert_allclose(reference.get_xdata(), grid)
    np.testing.assert_allclose(reference.get_ydata(), density)
    assert len(ax.collections) == 1  # Light filled reference envelope.
    assert ax.get_ylim() == (0, 1.07)
    config['references']['CUSTOM'] = dict(zip(KEYS, [0, 1, 2, 3, 6]))
    with pytest.raises(ValueError, match='explicit percentiles cannot define a KDE'):
        plot_comparison(config, predictions, refs, style, tmp_path, posteriors=posteriors)


def test_overlay_keeps_dataset_panels_separate(tmp_path, monkeypatch):
    import numpy as np
    from matplotlib.figure import Figure
    from taurex_analysis.plotting.eclipse_predictions import plot_comparison
    path, _ = setup_config(tmp_path)
    config, predictions, refs, _ = read_comparison(path)
    config['bands'].append('SECOND')
    config['datasets'].append(dict(name='Other dataset', models=[dict(model='other')]))
    posteriors = {}
    for band in config['bands']:
        for dataset, model, offset in [('Dataset', 'model', 0), ('Other dataset', 'other', 10)]:
            predictions[dataset, model, band] = [1+offset, 2+offset, 3+offset, 4+offset, 5+offset]
            posteriors[dataset, model, band] = (np.linspace(1+offset, 5+offset, 30), np.ones(30)/30)
    figures = []
    monkeypatch.setattr(Figure, 'savefig', lambda fig, *a, **k: figures.append(fig))
    plot_comparison(config, predictions, refs,
                    dict(display='posterior', posterior_layout='overlay', combine_bands=True),
                    tmp_path, posteriors=posteriors)
    axes = figures[0].axes
    assert len(axes) == 4
    assert axes[0].get_ylabel() == 'Dataset'
    assert axes[2].get_ylabel() == 'Other dataset'
    assert len(axes[0].lines) == 1  # Selected reference drawn once.
    assert len(axes[2].lines) == 2  # Only this dataset's model plus the shared reference.
    assert len(axes[1].lines) == len(axes[3].lines) == 1  # No reference for SECOND.
    assert axes[2].lines[0].get_xdata()[np.argmax(axes[2].lines[0].get_ydata())] > 10
    assert axes[0].get_xlim() == axes[2].get_xlim()
