"""Exercise stellar interpolation with a small offline FITS catalog."""
import json

import numpy as np
import pytest
from astropy.io import fits
from scipy.constants import Stefan_Boltzmann

from taurex_analysis.data.stellar import prepare_stellar


def grid(root, missing=False, bad=False):
    cache = root / 'phoenix'
    cache.mkdir()
    rows = []
    for t in (5000, 6000):
        for z in (-0.5, 0.0):
            filename = f'model_{t}_{z}.fits'
            wl = np.array([1., 2., 3.]) if z == 0 else np.array([0.5, 1., 2., 3., 4.])
            columns = [fits.Column(name='WAVELENGTH', format='D', array=wl*1e4)]
            for g, name in [(4., 'g40'), (5., 'g50')]:
                # Shape depends on z and g, but has a known bolometric integral.
                shape = 1 + .1*(g+z)*(wl-wl.mean())
                flux = shape * Stefan_Boltzmann*t**4/np.trapezoid(shape, wl)
                if missing and g == 5:
                    flux *= 0
                if bad:
                    flux *= 2
                columns.append(fits.Column(name=name, format='D', array=flux/10))
                rows.append((f'{t},{z},{g}', f'{filename}[{name}]'))
            fits.BinTableHDU.from_columns(columns).writeto(cache/filename)
    fits.BinTableHDU.from_columns([
        fits.Column(name='INDEX', format='40A', array=[x[0] for x in rows]),
        fits.Column(name='FILENAME', format='80A', array=[x[1] for x in rows]),
    ]).writeto(cache/'catalog.fits')
    system = dict(stellar_teff_K=5500, stellar_logg_cgs=4.5, stellar_metallicity_dex=-.25)
    (root/'stellar.json').write_text(json.dumps(system))
    return system


def test_trilinear_flux_and_common_coverage(tmp_path):
    grid(tmp_path)
    prepare_stellar(tmp_path)
    result = json.loads((tmp_path/'manifest.json').read_text())['phoenix_interpolation']
    assert len(result['corners']) == 8
    assert sum(p['weight'] for p in result['corners']) == 1
    assert result['metallicity_bracket_dex'] == [-.5, 0]
    with np.load(tmp_path/'stellar_spectrum.npz') as star:
        wl = star['wavelength_um']
        assert wl[0] == 1 and wl[-1] == 3
        expected = np.zeros(len(wl))
        for p in result['corners']:
            with fits.open(tmp_path/p['file']) as h:
                d=h[1].data
                expected += .125*np.interp(wl, d['WAVELENGTH']*1e-4, d[p['column']]*10)
        np.testing.assert_allclose(star['surface_flux_W_m2_um'], expected)


def test_exact_node(tmp_path):
    s = grid(tmp_path)
    s.update(stellar_teff_K=5000, stellar_logg_cgs=4., stellar_metallicity_dex=0.)
    (tmp_path/'stellar.json').write_text(json.dumps(s))
    prepare_stellar(tmp_path)
    m=json.loads((tmp_path/'manifest.json').read_text())['phoenix_interpolation']
    assert len(m['corners']) == 1
    assert m['target']['metallicity_dex'] == 0


@pytest.mark.parametrize('key,value', [('stellar_teff_K',7000), ('stellar_logg_cgs',6),
                                      ('stellar_metallicity_dex',.5)])
def test_outside_grid_preserves_runtime_outputs(tmp_path, key, value):
    s=grid(tmp_path);s[key]=value
    (tmp_path/'stellar.json').write_text(json.dumps(s))
    (tmp_path/'stellar_spectrum.npz').write_bytes(b'original')
    (tmp_path/'manifest.json').write_text('{}')
    with pytest.raises(ValueError, match='outside available PHOENIX grid'):
        prepare_stellar(tmp_path)
    assert (tmp_path/'stellar_spectrum.npz').read_bytes() == b'original'
    assert (tmp_path/'manifest.json').read_text() == '{}'


def test_zero_filled_gravity_is_unavailable(tmp_path):
    grid(tmp_path, missing=True)
    with pytest.raises(ValueError, match='logg.*outside available'):
        prepare_stellar(tmp_path)


def test_bad_bolometric_flux_is_not_renormalized(tmp_path):
    grid(tmp_path, bad=True)
    with pytest.raises(ValueError, match='bolometric validation failed'):
        prepare_stellar(tmp_path)
    assert not (tmp_path/'stellar_spectrum.npz').exists()
