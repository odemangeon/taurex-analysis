"""Exercise stellar interpolation with a small offline FITS catalog."""
import json
from io import BytesIO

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


@pytest.mark.parametrize('pins,count', [
    ({'grid_teff': 6000}, 4), ({'grid_metallicity': 0.}, 4),
    ({'grid_logg': 4.}, 4),
    ({'grid_teff': 6000, 'grid_metallicity': 0.}, 2),
    ({'grid_teff': 6000, 'grid_metallicity': 0., 'grid_logg': 4.}, 1),
])
def test_pinned_axes_match_explicit_target(tmp_path, pins, count):
    original = grid(tmp_path)
    prepare_stellar(tmp_path, **pins)
    manifest = json.loads((tmp_path/'manifest.json').read_text())
    result = manifest['phoenix_interpolation']
    assert manifest['stellar'] == original
    assert json.loads((tmp_path/'stellar.json').read_text()) == original
    assert result['target'] == dict(temperature_K=5500, logg_cgs=4.5, metallicity_dex=-.25)
    assert len(result['corners']) == count
    with np.load(tmp_path/'stellar_spectrum.npz') as data:
        expected = data['surface_flux_W_m2_um'].copy()
    mapping = {'grid_teff': ('stellar_teff_K', 'temperature_K'),
               'grid_logg': ('stellar_logg_cgs', 'logg_cgs'),
               'grid_metallicity': ('stellar_metallicity_dex', 'metallicity_dex')}
    for key, value in pins.items():
        config_key, provenance_key = mapping[key]
        original[config_key] = value
        assert result['effective_target'][provenance_key] == value
        assert result['pinned_grid'][provenance_key] == value
    (tmp_path/'stellar.json').write_text(json.dumps(original))
    prepare_stellar(tmp_path)
    with np.load(tmp_path/'stellar_spectrum.npz') as data:
        np.testing.assert_allclose(data['surface_flux_W_m2_um'], expected)


@pytest.mark.parametrize('pins', [{'grid_teff': 5500}, {'grid_metallicity': -.25},
                                {'grid_logg': 4.5}, {'grid_teff': float('nan')}])
def test_invalid_pin_preserves_outputs(tmp_path, pins):
    grid(tmp_path)
    (tmp_path/'stellar_spectrum.npz').write_bytes(b'original')
    (tmp_path/'manifest.json').write_text('{}')
    with pytest.raises(ValueError, match='not an available exact grid point'):
        prepare_stellar(tmp_path, **pins)
    assert (tmp_path/'stellar_spectrum.npz').read_bytes() == b'original'
    assert (tmp_path/'manifest.json').read_text() == '{}'


def test_pinned_cli_and_diagnostics_before_validation(tmp_path, capsys):
    from taurex_analysis.cli import main
    grid(tmp_path, bad=True)
    with pytest.raises(ValueError, match='bolometric validation failed'):
        main(['prepare-stellar', str(tmp_path), '--grid-teff', '6000',
              '--grid-logg', '4', '--grid-metallicity', '0'])
    out = capsys.readouterr().out
    assert 'Stellar target: Teff=5500 K, logg=4.5, [M/H]=-0.25' in out
    assert 'nearest available bounding points: -0.5, 0' in out
    assert 'nearest available bounding points: 5000, 6000' in out
    assert 'nearest available bounding points: 4, 5' in out
    assert 'Pinned: 6000 (weight 1)' in out


def test_zero_filled_pin_is_unavailable(tmp_path):
    grid(tmp_path, missing=True)
    with pytest.raises(ValueError, match='not an available exact grid point'):
        prepare_stellar(tmp_path, grid_logg=5)


def test_persistent_grid_and_cli_precedence(tmp_path):
    from taurex_analysis.cli import main
    config = grid(tmp_path)
    config['phoenix_grid'] = dict(teff_K=6000, metallicity_dex=0., logg_cgs=4.)
    path = tmp_path / 'stellar.json'
    path.write_text(json.dumps(config))

    def result():
        manifest = json.loads((tmp_path/'manifest.json').read_text())
        assert manifest['stellar'] == config
        assert json.loads(path.read_text()) == config
        return manifest['phoenix_interpolation']

    main(['prepare-stellar', str(tmp_path)])
    assert result()['effective_target'] == dict(temperature_K=6000, logg_cgs=4., metallicity_dex=0.)
    assert len(result()['corners']) == 1
    main(['prepare-stellar', str(tmp_path), '--grid-teff', '5000'])
    assert result()['pinned_grid'] == dict(temperature_K=5000, logg_cgs=4., metallicity_dex=0.)
    main(['prepare-stellar', str(tmp_path)])
    assert result()['effective_target']['temperature_K'] == 6000
    del config['phoenix_grid']['teff_K']
    path.write_text(json.dumps(config))
    main(['prepare-stellar', str(tmp_path)])
    assert result()['effective_target']['temperature_K'] == 5500
    assert len(result()['corners']) == 2
    assert 'temperature_K' not in result()['pinned_grid']


@pytest.mark.parametrize('settings', [None, [], {'teff': 6000}, {'teff_K': None},
                                    {'teff_K': '6000'}, {'logg_cgs': True},
                                    {'metallicity_dex': float('inf')}])
def test_invalid_persistent_settings(tmp_path, settings):
    config = grid(tmp_path)
    config['phoenix_grid'] = settings
    (tmp_path/'stellar.json').write_text(json.dumps(config))
    with pytest.raises(ValueError, match='phoenix_grid'):
        prepare_stellar(tmp_path)
    assert not (tmp_path/'stellar_spectrum.npz').exists()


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


def test_force_download_refreshes_required_files(tmp_path, monkeypatch):
    from taurex_analysis.cli import main
    from taurex_analysis.data import preparation
    from taurex_analysis.data.stellar import BASE_URL

    grid(tmp_path)
    cache = tmp_path / 'phoenix'
    remote = {p.name: p.read_bytes() for p in cache.glob('*.fits')}
    calls = []

    def fetch(url, timeout):
        name = url.removeprefix(BASE_URL)
        calls.append(name)
        return BytesIO(remote[name])

    monkeypatch.setattr(preparation, 'urlopen', fetch)
    main(['prepare-stellar', str(tmp_path)])
    assert calls == []
    for path in cache.glob('*.fits'):
        path.write_bytes(b'stale cache')
    main(['prepare-stellar', str(tmp_path), '--force-download'])
    assert sorted(calls) == sorted(remote)
    for name, data in remote.items():
        assert (cache / name).read_bytes() == data


def test_failed_refresh_preserves_cached_file(tmp_path, monkeypatch):
    from taurex_analysis.data import preparation

    path = tmp_path / 'source.fits'
    path.write_bytes(b'original')

    def fail(url, timeout):
        raise OSError('download failed')

    monkeypatch.setattr(preparation, 'urlopen', fail)
    with pytest.raises(OSError, match='download failed'):
        preparation.download('https://example.test/source.fits', path, force=True)
    assert path.read_bytes() == b'original'
