"""Independent preparation preserves the other component's inputs."""
import json
from pathlib import Path

import numpy as np
import pytest

from taurex_analysis.data.response_library import publish, prepare_response_manifest


def test_filter_registration_preserves_stellar_inputs_and_rejects_unknown(tmp_path):
    staging = tmp_path / 'staging'
    (staging / 'responses').mkdir(parents=True)
    (staging / 'responses/X.csv').write_text('wavelength_um,response\n1,0\n2,1\n3,0\n')
    metadata = {'id': 'X', 'response_type': 'photon'}
    (staging / 'manifest.json').write_text(json.dumps({'responses': {'X': metadata}}))
    bundle = publish(staging, tmp_path / 'library')
    inputs = tmp_path / 'inputs'
    inputs.mkdir()
    original = {'stellar': {'stellar_teff_K': 6100}, 'files': {'star': {'sha256': 'retained'}}}
    (inputs / 'manifest.json').write_text(json.dumps(original))
    (inputs / 'stellar_spectrum.npz').write_bytes(b'untouched')
    prepare_response_manifest(inputs, bundle, ['X'])
    result = json.loads((inputs / 'manifest.json').read_text())
    assert result == dict(original, responses={'X': metadata})
    assert (inputs / 'stellar_spectrum.npz').read_bytes() == b'untouched'
    before = (inputs / 'manifest.json').read_bytes()
    with pytest.raises(ValueError, match='Unknown bundle response'):
        prepare_response_manifest(inputs, bundle, ['missing'])
    assert (inputs / 'manifest.json').read_bytes() == before


def test_stellar_preparation_preserves_responses_without_response_sources(tmp_path):
    fits = pytest.importorskip('astropy.io.fits')
    from scipy.constants import Stefan_Boltzmann
    from taurex_analysis.data.stellar import prepare_stellar

    system = {'stellar_teff_K': 6100, 'stellar_logg_cgs': 4.25,
              'stellar_metallicity_dex': 0.3}
    (tmp_path / 'stellar.json').write_text(json.dumps(system))
    original = {'responses': {'custom': {'response_type': 'photon'}},
                'spectral_bins': 'bins.csv', 'files': {'custom-source': {'note': 'keep'}}}
    (tmp_path / 'manifest.json').write_text(json.dumps(original))
    (tmp_path / 'phoenix').mkdir()
    for temp in (6000, 6200):
        # Synthetic bolometrically normalized grid solely for testing data flow.
        flux = Stefan_Boltzmann * temp**4 / 9 / 10
        columns = [fits.Column(name='WAVELENGTH', format='D', array=[10000., 100000.])]
        columns += [fits.Column(name=name, format='D', array=[flux, flux])
                    for name in ('g40', 'g45')]
        fits.BinTableHDU.from_columns(columns).writeto(tmp_path / 'phoenix' / f'phoenixp03_{temp}.fits')
    entries = [(f'{temp},0.3,{g}', f'phoenixp03_{temp}.fits[{col}]')
               for temp in (6000, 6200) for g, col in ((4.0, 'g40'), (4.5, 'g45'))]
    fits.BinTableHDU.from_columns([
        fits.Column(name='INDEX', format='40A', array=[x[0] for x in entries]),
        fits.Column(name='FILENAME', format='80A', array=[x[1] for x in entries]),
    ]).writeto(tmp_path / 'phoenix/catalog.fits')
    prepare_stellar(tmp_path)
    result = json.loads((tmp_path / 'manifest.json').read_text())
    assert result['responses'] == original['responses']
    assert result['spectral_bins'] == 'bins.csv'
    assert result['files']['custom-source'] == original['files']['custom-source']
    assert result['stellar'] == system
    assert not (tmp_path / 'responses').exists()
    with np.load(tmp_path / 'stellar_spectrum.npz') as star:
        np.testing.assert_allclose(star['wavelength_um'], [1, 10])
        assert np.all(star['surface_flux_W_m2_um'] > 0)
