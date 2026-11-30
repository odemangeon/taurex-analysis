"""Response conventions determine integration weights, independent of hardware."""
import json

import numpy as np
import pytest

from taurex_analysis.data.photometry import PhotometryContext
from taurex_analysis.data.response_library import validate_response_type


@pytest.mark.parametrize('kind', ['photon', 'energy'])
def test_response_convention_controls_wavelength_factor(tmp_path, kind):
    (tmp_path/'stellar.json').write_text('{}')
    (tmp_path/'manifest.json').write_text(json.dumps({
        'stellar': {}, 'responses': {'X': {'id': 'X', 'response_type': kind}}}))
    (tmp_path/'responses').mkdir()
    wave = np.array([1., 2., 3.])
    response = np.array([.2, 1., .4])
    flux = np.array([3., 2., 1.])
    np.savetxt(tmp_path/'responses/X.csv', np.c_[wave, response], delimiter=',',
               header='wavelength_um,response', comments='')
    np.savez(tmp_path/'stellar_spectrum.npz', wavelength_um=wave, surface_flux_W_m2_um=flux)
    context = PhotometryContext([{'band': 'X', 'wavelength_um': 2.}], tmp_path)
    grid, weight, denominator = context.band_integrals['X']
    expected = response * wave if kind == 'photon' else response
    np.testing.assert_array_equal(grid, wave)
    np.testing.assert_allclose(weight, expected)
    assert denominator == pytest.approx(np.trapezoid(flux*expected, wave))


@pytest.mark.parametrize('metadata', [{}, {'response_type': 'unknown'},
    {'detector_type': 1, 'weighting': 'photon'},
    {'response_type': 'photon', 'weighting': 'photon'},
    {'response_type': 'energy', 'detector_type': 0}])
def test_ambiguous_or_old_metadata_rejected(metadata):
    with pytest.raises(ValueError, match='Use response_type'):
        validate_response_type(metadata)
