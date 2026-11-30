"""Experiment-owned radius ratios and consistent measurement temperatures."""
import json
from pathlib import Path

import numpy as np
import pytest

from taurex_analysis.config import load, resolve
from taurex_analysis.retrieval.problem import build
from taurex_analysis.retrieval.runner import physical_paths
from taurex_analysis.results.io import write_json, save_posterior
from taurex_analysis.results.provenance import hashes
from taurex_analysis.retrieval.samplers.base import SamplingResult
from taurex_analysis.postprocess.predictions import process
from taurex_analysis.physics.brightness import band_brightness_temperature

EXAMPLE = Path(__file__).resolve().parents[1] / 'planets/HD149026b_example/experiments/blackbody_fullSpitzer.json'


@pytest.mark.parametrize('free', [False, True])
def test_measurement_temperature_uses_experiment_radius(tmp_path, free):
    config = load(EXAMPLE)
    if not free:
        config['priors'].pop('radius_ratio')
        config['model']['fixed'] = {'radius_ratio': .08}
    problem = build(config)
    assert problem.model.radius_ratio == pytest.approx(.0518 if free else .08)
    # Posterior median differs from both the prior center and the last sample.
    radii = [.06, .08, .10]
    samples = np.array([[1800., r] if free else [1800.] for r in radii])
    weights = np.array([.1, .8, .1])
    source = tmp_path / 'run'
    source.mkdir()
    write_json(source/'experiment.json', config)
    write_json(source/'observations.json', problem.rows)
    write_json(source/'provenance.json', {'physical_inputs': hashes(physical_paths(config, problem.model))})
    save_posterior(source, SamplingResult(samples, weights,
        np.array([problem.log_likelihood(s) for s in samples]), problem.names, 0., 0.))
    output = process(source, tmp_path/'analysis', {'posterior_draws': 1})
    with np.load(output/'posterior_predictions.npz') as data:
        for row, values in zip(problem.rows, data['measurement_tb']):
            expected = band_brightness_temperature(row['depth_ppm']*1e-6, .08,
                                                   problem.model.band_integrals[row['band']])
            assert values[2] == pytest.approx(expected)
        # Blackbody model brightness remains 1800 K with either fitted or fixed radius.
        np.testing.assert_allclose(data['band_tb_quantiles'], 1800., atol=1e-5)
    meta = json.loads((output/'analysis.json').read_text())['measurement_brightness_radius_ratio']
    assert meta['value'] == pytest.approx(.08)
    assert meta['source'] == ('posterior_median' if free else 'fixed')
    assert 'radius_ratio_mean' not in problem.model.system
    assert 'stellar.json' in {p.name for p in physical_paths(config, problem.model)}


def test_radius_configuration_is_explicit_and_unambiguous():
    config = load(EXAMPLE)
    config['model']['fixed'] = {'radius_ratio': .08}
    with pytest.raises(ValueError, match='not both'):
        resolve(config, EXAMPLE.parent)
    config['priors'].pop('radius_ratio')
    config['model']['fixed'].clear()
    with pytest.raises(ValueError, match='Specify priors.radius_ratio'):
        resolve(config, EXAMPLE.parent)
    config['model']['fixed']['radius_ratio'] = 0
    with pytest.raises(ValueError, match='positive finite'):
        resolve(config, EXAMPLE.parent)
