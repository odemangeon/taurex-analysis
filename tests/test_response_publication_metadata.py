"""Publication must preserve provenance and report its absence."""
import json
import warnings

import pytest

from taurex_analysis.data.response_library import publish, validate


def staging(tmp_path, metadata):
    inputs = tmp_path / 'inputs'
    (inputs / 'responses').mkdir(parents=True)
    (inputs / 'responses/BAND.csv').write_text('wavelength_um,response\n1,0\n2,1\n3,0\n')
    (inputs / 'manifest.json').write_text(json.dumps({
        'responses': {'BAND': {'id': 'local/BAND', 'response_type': 'photon'}},
        'preparation_metadata': metadata,
    }))
    return inputs


@pytest.mark.parametrize('prefix', ['', 'responses/'])
def test_publication_preserves_preparation_metadata(tmp_path, prefix):
    provenance = {'derived_from': 'source.dat', 'processing': 'linear interpolation'}
    files = {prefix + 'BAND.csv': provenance, 'stellar.json': {'unrelated': True}}
    inputs = staging(tmp_path, files)
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        destination = publish(inputs, tmp_path / 'library')
    assert validate(destination)['preparation_metadata'] == {'BAND.csv': provenance}


@pytest.mark.parametrize('files', [{}, {'stellar.json': {}}])
def test_publication_warns_on_empty_metadata_including_existing_bundle(tmp_path, files):
    inputs = staging(tmp_path, files)
    for _ in range(2):
        with pytest.warns(UserWarning, match='empty preparation_metadata'):
            destination = publish(inputs, tmp_path / 'library')
        assert validate(destination)['preparation_metadata'] == {}


def test_conflicting_metadata_is_not_silently_discarded(tmp_path):
    inputs = staging(tmp_path, {'BAND.csv': {'processing': 'one'},
                              'responses/BAND.csv': {'processing': 'two'}})
    with pytest.raises(ValueError, match='Conflicting preparation metadata for BAND.csv'):
        publish(inputs, tmp_path / 'library')
    assert not (tmp_path / 'library').exists()


@pytest.mark.parametrize('nested', [False, True])
def test_old_layout_is_not_read(tmp_path, nested):
    inputs = staging(tmp_path, {})
    path = inputs / 'manifest.json'
    manifest = json.loads(path.read_text())
    del manifest['preparation_metadata']
    old = {'BAND.csv': {'processing': 'old layout'}}
    manifest['files'] = {'preparation_metadata': old} if nested else old
    path.write_text(json.dumps(manifest))
    with pytest.warns(UserWarning, match='top-level preparation_metadata'):
        destination = publish(inputs, tmp_path / 'library')
    assert validate(destination)['preparation_metadata'] == {}
