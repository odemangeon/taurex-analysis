"""Observation identity, repeated bands, and semantic run verification."""
import csv
import json
from pathlib import Path

import numpy as np
import pytest

from taurex_analysis.data.measurements import read_measurements, verify_measurements
from taurex_analysis.results.loading import load_run
from taurex_analysis.results.provenance import hashes


def catalog(path, rows):
    with path.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def observation(**changes):
    return dict(dict(band='IRAC1', wavelength_um=3.6, depth_ppm=1882,
                     sigma_ppm=48, enabled='true', group='IRAC', reference='source'), **changes)


def test_old_format_and_repeated_band_selection(tmp_path):
    path = catalog(tmp_path/'measurements.csv', [observation()])
    assert read_measurements(path)[0]['measurement_id'] == 'IRAC1'
    rows = [observation(measurement_id='visit1'),
            observation(measurement_id='visit2', depth_ppm=1900, enabled='false')]
    catalog(path, rows)
    assert len(read_measurements(path)) == 1
    for selector in ('IRAC', 'IRAC1'):
        assert len(read_measurements(path, [selector])) == 2
    assert [r['measurement_id'] for r in read_measurements(path, ['visit2'])] == ['visit2']
    assert len(read_measurements(path, ['IRAC', 'visit1'])) == 2


@pytest.mark.parametrize('ids', [('', ''), ('same', 'same'), ('IRAC1', '')])
def test_duplicate_ids_rejected(tmp_path, ids):
    path = catalog(tmp_path/'measurements.csv', [observation(measurement_id=i) for i in ids])
    with pytest.raises(ValueError, match='Duplicate measurement_id'):
        read_measurements(path)


def test_semantic_comparison_ignores_format_metadata_and_extra_rows(tmp_path):
    saved = [observation()]
    path = catalog(tmp_path/'measurements.csv', [
        observation(band='WIRCAM', depth_ppm=1700),
        observation(depth_ppm='1882.0', enabled='false', group='other', reference='edited')])
    verify_measurements(path, saved)


@pytest.mark.parametrize('field,value', [('band', 'IRAC2'), ('wavelength_um', 3.7),
                                        ('depth_ppm', 1900), ('sigma_ppm', 60)])
def test_fitted_value_changes_rejected(tmp_path, field, value):
    saved = [observation(measurement_id='visit1')]
    path = catalog(tmp_path/'measurements.csv', [dict(saved[0], **{field: value})])
    with pytest.raises(ValueError, match=f'visit1.{field}'):
        verify_measurements(path, saved)


def test_missing_observation_rejected(tmp_path):
    path = catalog(tmp_path/'measurements.csv', [observation(measurement_id='visit2')])
    with pytest.raises(ValueError, match='missing.*visit1'):
        verify_measurements(path, [observation(measurement_id='visit1')])


def test_load_run_checks_saved_rows_and_other_hashes(tmp_path, monkeypatch):
    # Exercise run loading with actual files, independent of response bundles.
    import taurex_analysis.results.loading as loading
    path = catalog(tmp_path/'measurements.csv', [observation()])
    other = tmp_path/'stellar.json'
    other.write_text('{}')
    config = dict(measurements=str(path), priors={'T_day': {}})
    (tmp_path/'experiment.json').write_text(json.dumps(config))
    (tmp_path/'observations.json').write_text(json.dumps([observation()]))
    provenance = dict(physical_inputs=hashes([path, other]),
                      artifacts=hashes([tmp_path/'observations.json', tmp_path/'experiment.json']))
    (tmp_path/'provenance.json').write_text(json.dumps(provenance))
    monkeypatch.setattr(loading, 'resolve', lambda config, source: config)
    monkeypatch.setattr(loading, 'load_posterior', lambda source: {'names': ['T_day']})
    catalog(path, [observation(), observation(band='WIRCAM')])
    _, rows, _, checked, _ = load_run(tmp_path)
    assert len(rows) == 1
    assert rows[0]['measurement_id'] == 'IRAC1'
    audit = checked['measurement_validation']
    assert audit['saved_sha256'] != audit['current_sha256']
    assert json.loads((tmp_path/'provenance.json').read_text()) == provenance
    other.write_text('changed')
    with pytest.raises(ValueError, match='Input differs'):
        load_run(tmp_path)
    load_run(tmp_path, verify_inputs=False)
    other.write_text('{}')
    catalog(path, [observation(depth_ppm=1900)])
    with pytest.raises(ValueError, match='IRAC1.depth_ppm'):
        load_run(tmp_path)
    catalog(path, [observation()])
    (tmp_path/'observations.json').write_text('[]')
    with pytest.raises(ValueError, match='Input differs'):
        load_run(tmp_path)


def test_repeated_band_blackbody_likelihood(tmp_path):
    from taurex_analysis.config import load
    from taurex_analysis.retrieval.problem import build
    root = Path(__file__).resolve().parents[1]
    config = load(root/'planets/HD149026b/experiments/blackbody_IRAC2.json')
    config['measurements'] = str(catalog(tmp_path/'measurements.csv', [
        observation(band='IRAC2', wavelength_um=4.5, measurement_id='visit1'),
        observation(band='IRAC2', wavelength_um=4.5, measurement_id='visit2', depth_ppm=1900)]))
    config['selection'] = ['IRAC2']
    problem = build(config)
    parameters = problem.prior_transform([.5]*len(problem.names))
    problem.update_model(parameters)
    prediction = problem.model.model()[1]
    assert len(prediction) == 2
    assert prediction[0] == prediction[1]
    expected = np.sum(-np.log(problem.errors*np.sqrt(2*np.pi))
                      -.5*((prediction-problem.observed)/problem.errors)**2)
    assert problem.log_likelihood(parameters) == pytest.approx(expected)


def test_repeated_observations_matched_by_id_not_order(tmp_path):
    saved = [observation(measurement_id='visit1'),
             observation(measurement_id='visit2', depth_ppm=1900)]
    path = catalog(tmp_path/'measurements.csv', list(reversed(saved)))
    verify_measurements(path, saved)
    catalog(path, [saved[1], dict(saved[0], depth_ppm=1900)])
    with pytest.raises(ValueError, match='visit1.depth_ppm'):
        verify_measurements(path, saved)
    catalog(path, [saved[0], saved[0]])
    with pytest.raises(ValueError, match='Duplicate measurement_id'):
        verify_measurements(path, saved)
