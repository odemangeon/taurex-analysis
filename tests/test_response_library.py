"""Shared response bundles preserve integration and historical paths."""
import json
from pathlib import Path
import shutil

import numpy as np
import pytest

from taurex_analysis.config import resolve
from taurex_analysis.data.response_library import publish, validate, refuse_linked_outputs
from taurex_analysis.data.measurements import read_measurements
from taurex_analysis.data.photometry import PhotometryContext
from taurex_analysis.models.blackbody import ThermalModel
from taurex_analysis.retrieval.runner import physical_paths
from taurex_analysis.results.provenance import hashes, verify

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT/'planets/HD149026b/inputs'


@pytest.mark.parametrize('missing', [True, False])
def test_bundle_missing_response_is_distinct_from_metadata_mismatch(tmp_path, missing):
    inputs = tmp_path/'inputs'
    inputs.mkdir()
    (inputs/'stellar.json').write_text('{}')
    (inputs/'manifest.json').write_text(json.dumps({
        'stellar': {}, 'responses': {'WIRCAM-CH4off': {'response_type': 'photon'}},
    }))
    np.savez(inputs/'stellar_spectrum.npz', wavelength_um=[1., 2.],
             surface_flux_W_m2_um=[1., 1.])
    bundle = tmp_path/'bundle'
    bundle.mkdir()
    responses = {} if missing else {'WIRCAM-CH4off': {'response_type': 'energy'}}
    (bundle/'library.json').write_text(json.dumps({
        'schema_version': 1, 'responses': responses, 'files': {},
    }))
    message = ('Response missing from bundle: WIRCAM-CH4off' if missing else
               'Response metadata differs from input manifest: WIRCAM-CH4off')
    with pytest.raises(ValueError, match=message) as error:
        PhotometryContext([], inputs, responses_path=bundle)
    if missing:
        assert str(bundle) in str(error.value)


def test_shared_library_reproduces_irac_and_nircam_and_tracks_sources(tmp_path):
    directory = publish(INPUTS, tmp_path/'library')
    description = validate(directory)
    assert 'NIRCAM_bins.csv' not in description['files']
    assert 'source_files/NIRCam_GRISM_TP.csv' in description['files']
    assert publish(INPUTS, tmp_path/'library') == directory
    rows = read_measurements(INPUTS/'measurements.csv', ['IRAC', 'NIRCAM-F322W2', 'NIRCAM-F444W'])
    original = ThermalModel(rows, INPUTS)
    shared = ThermalModel(rows, INPUTS, responses_path=directory)
    for band in [r['band'] for r in rows]+['CHEOPS','TESS']:
        assert shared.band_depth(band) == original.band_depth(band)
    config = dict(inputs=str(INPUTS), measurements=str(INPUTS/'measurements.csv'),responses_path=str(directory))
    paths = physical_paths(config, shared)
    assert directory/'library.json' in paths
    assert directory/'IRAC1.csv' in paths
    assert INPUTS/'responses/NIRCAM_bins.csv' in paths
    assert directory/'source_files/NIRCam_GRISM_TP.csv' in paths
    with (directory/'IRAC1.csv').open('a') as handle:
        handle.write('\n')
    with pytest.raises(ValueError,match='content changed'):
        ThermalModel(rows, INPUTS, responses_path=directory)


def test_explicit_external_responses_work_without_local_curves(tmp_path):
    directory = publish(INPUTS, tmp_path/'library')
    inputs = tmp_path/'planet'
    inputs.mkdir()
    for name in ('system.json','manifest.json','stellar_spectrum.npz','measurements.csv'):
        shutil.copyfile(INPUTS/name,inputs/name)
    (inputs/'responses').mkdir()
    shutil.copyfile(INPUTS/'responses/NIRCAM_bins.csv',inputs/'responses/NIRCAM_bins.csv')
    rows = read_measurements(inputs/'measurements.csv',['NIRCAM-F444W'])
    model = ThermalModel(rows,inputs,responses_path=directory)
    assert np.isfinite(model.band_depth(rows[0]['band']))
    assert not (inputs/'responses/IRAC1.csv').exists()


def test_legacy_hashes_follow_aliases_but_detect_changed_bytes(tmp_path):
    old = tmp_path/'old'; old.mkdir()
    response = old/'response.csv';response.write_text('original')
    expected = hashes([response])
    new = tmp_path/'shared.csv';response.rename(new)
    response.symlink_to(new)
    verify(expected)
    with pytest.raises(ValueError,match='linked shared responses'):
        refuse_linked_outputs(old)
    new.write_text('changed')
    with pytest.raises(ValueError,match='Input differs'):
        verify(expected)


def test_filter_path_resolves_relative_to_experiment(tmp_path):
    config = json.loads((ROOT/'planets/HD149026b/experiments/blackbody_IRAC2.json').read_text())
    config['inputs'] = str(INPUTS)
    config['responses_path'] = '../responses'
    assert resolve(config,tmp_path)['responses_path'] == str((tmp_path/'../responses').resolve())


def test_old_response_names_are_not_accepted(tmp_path):
    config = json.loads((ROOT/'planets/HD149026b/experiments/blackbody_IRAC2.json').read_text())
    config['filters_path'] = config.pop('responses_path')
    with pytest.raises(ValueError, match='Use responses_path'):
        resolve(config, tmp_path)
    (tmp_path/'library.json').write_text(json.dumps({'schema_version': 1, 'filters': {}, 'files': {}}))
    with pytest.raises(ValueError, match='responses mapping'):
        validate(tmp_path)
