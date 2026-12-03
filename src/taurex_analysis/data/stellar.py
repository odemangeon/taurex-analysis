"""Prepare a single stellar surface spectrum from the STScI PHOENIX catalog."""
import json
from itertools import product
from pathlib import Path, PurePosixPath
import re

import numpy as np
from astropy.io import fits
from scipy.constants import Stefan_Boltzmann

BASE_URL = 'https://ssb.stsci.edu/trds/grid/phoenix/'


def bracket(values, target, label):
    """Return bounding grid values and linear weights, with no extrapolation."""
    values = np.unique(values)
    if not len(values):
        raise ValueError(f'No common available PHOENIX grid for {label}')
    if not np.isfinite(target) or target < values[0] or target > values[-1]:
        raise ValueError(f'{label}={target} outside available PHOENIX grid '
                         f'[{values[0]:g}, {values[-1]:g}]; extrapolation is not supported')
    if target in values:
        return [(float(target), 1.0)]
    lo, hi = values[values < target][-1], values[values > target][0]
    return [(float(lo), float((hi-target)/(hi-lo))),
            (float(hi), float((target-lo)/(hi-lo)))]


def read_catalog(path):
    """Read catalog coordinates (Teff, metallicity, logg) and FITS references."""
    points = {}
    with fits.open(path) as hdus:
        for row in hdus[1].data:
            coordinate = tuple(float(x) for x in row['INDEX'].strip().split(','))
            match = re.fullmatch(r'([^\[\]]+)\[([^\[\]]+)\]', row['FILENAME'].strip())
            if len(coordinate) != 3 or not np.isfinite(coordinate).all() or match is None:
                raise ValueError('Invalid PHOENIX catalog entry')
            filename, column = match.groups()
            relative = PurePosixPath(filename)
            if relative.is_absolute() or '..' in relative.parts or not filename.endswith('.fits'):
                raise ValueError(f'Invalid PHOENIX catalog path: {filename}')
            points[coordinate] = (filename, column)
    return points


def select_axis(values, target, fixed, label):
    """Report nearby available nodes, then interpolate or select an exact node."""
    values = np.unique(list(values))
    below = values[values <= target]
    above = values[values >= target]
    nearby = sorted(set(([float(below[-1])] if len(below) else []) +
                        ([float(above[0])] if len(above) else [])))
    print(f'{label}: target={target:g}; nearest available bounding points: '
          + (', '.join(f'{v:g}' for v in nearby) or 'none'), flush=True)
    if fixed is not None:
        if not np.isfinite(fixed) or fixed not in values:
            raise ValueError(f'Pinned {label}={fixed:g} is not an available exact grid point')
        selected = [(float(fixed), 1.0)]
    else:
        selected = bracket(values, target, label)
    print('  ' + ('Pinned' if fixed is not None else 'Selected') + ': '
          + ', '.join(f'{v:g} (weight {w:g})' for v, w in selected), flush=True)
    return selected


def prepare_stellar(root, *, force_download=False, grid_teff=None,
                    grid_logg=None, grid_metallicity=None):
    """Interpolate PHOENIX in Teff, logg and metallicity for an inputs directory.

    Read stellar.json and cache the catalog/source FITS under root/phoenix.
    Preserve unrelated manifest entries; replace runtime outputs only after
    all selected spectra pass validation. stellar_metallicity_dex is the
    required metallicity interpolation target. Optional grid_* values pin axes
    to exact available nodes without modifying the original stellar parameters,
    overriding corresponding persistent phoenix_grid settings in stellar.json.
    """
    from .preparation import download

    root = Path(root)
    config = json.loads((root / 'stellar.json').read_text())
    pins = config.get('phoenix_grid', {})
    if not isinstance(pins, dict):
        raise ValueError('phoenix_grid must be an object')
    unknown = set(pins) - {'teff_K', 'logg_cgs', 'metallicity_dex'}
    if unknown:
        raise ValueError(f'Unknown phoenix_grid settings: {", ".join(sorted(unknown))}')
    for key, value in pins.items():
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not np.isfinite(value)):
            raise ValueError(f'phoenix_grid.{key} must be a finite number; '
                             'omit the key to interpolate that axis')
    grid_teff = pins.get('teff_K') if grid_teff is None else grid_teff
    grid_logg = pins.get('logg_cgs') if grid_logg is None else grid_logg
    grid_metallicity = pins.get('metallicity_dex') if grid_metallicity is None else grid_metallicity
    t = float(config['stellar_teff_K'])
    g = float(config['stellar_logg_cgs'])
    z = float(config['stellar_metallicity_dex'])
    if not np.isfinite([t, g, z]).all():
        raise ValueError('Stellar temperature, logg and metallicity must be finite')
    print(f'Stellar target: Teff={t:g} K, logg={g:g}, [M/H]={z:g}', flush=True)
    effective = dict(temperature_K=t if grid_teff is None else grid_teff,
                     logg_cgs=g if grid_logg is None else grid_logg,
                     metallicity_dex=z if grid_metallicity is None else grid_metallicity)
    manifest_path = root / 'manifest.json'
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    cache = root / 'phoenix'
    cache.mkdir(parents=True, exist_ok=True)
    records = {}

    def source(relative):
        path = cache / relative
        records[str(path.relative_to(root))] = download(BASE_URL + relative, path,
                                                      force=force_download)
        return path

    catalog_path = source('catalog.fits')
    points = read_catalog(catalog_path)
    metals = select_axis([p[1] for p in points], z, grid_metallicity, 'metallicity [M/H]')
    # A rectangular cell avoids changing interpolation rules between planes.
    temperatures = set.intersection(*[{p[0] for p in points if p[1] == m}
                                     for m, _ in metals])
    temps = select_axis(temperatures, t, grid_teff, 'Teff (K) at selected metallicities')
    # Inspect actual gravity columns: catalog entries can denote zero-filled models.
    spectra = {}
    grids = {}
    for (temp, _), (metal, _) in product(temps, metals):
        candidates = {p[2]: ref for p, ref in points.items() if p[:2] == (temp, metal)}
        valid = {}
        for filename in sorted({ref[0] for ref in candidates.values()}):
            path = source(filename)
            with fits.open(path) as hdus:
                data = hdus[1].data
                wl = np.asarray(data['WAVELENGTH'], dtype=float) * 1e-4
                if (not np.isfinite(wl).all() or np.any(wl <= 0)
                        or np.any(np.diff(wl) <= 0) or len(wl) < 2):
                    raise ValueError(f'Invalid wavelength grid: {filename}')
                for gravity, (file, column) in candidates.items():
                    if file != filename or column not in data.names:
                        continue
                    flux = np.asarray(data[column], dtype=float) * 10
                    if not np.any(flux != 0):
                        continue
                    valid[gravity] = (filename, column)
                    spectra[(temp, metal, gravity)] = (wl.copy(), flux.copy())
        grids[(temp, metal)] = valid
    common_gravities = set.intersection(*(set(v) for v in grids.values()))
    gravities = select_axis(common_gravities, g, grid_logg,
                           'logg at selected temperature/metallicity corners')
    corners = []
    arrays = []
    for (temp, wt), (metal, wz), (gravity, wg) in product(temps, metals, gravities):
        wl, flux = spectra[(temp, metal, gravity)]
        filename, column = grids[(temp, metal)][gravity]
        if not np.isfinite(flux).all() or np.any(flux < 0) or not np.any(flux > 0):
            raise ValueError(f'Invalid PHOENIX flux: {filename}[{column}]')
        ratio = float(np.trapezoid(flux, wl)/(Stefan_Boltzmann * temp**4))
        if not .92 < ratio < 1.08:
            raise ValueError(f'PHOENIX bolometric validation failed: {filename}[{column}] '
                             f'integral/(sigma Teff^4)={ratio:.6g}; expected 0.92–1.08. '
                             'No renormalization or substitution was applied.')
        weight = wt*wz*wg
        corners.append(dict(temperature_K=temp, metallicity_dex=metal, logg_cgs=gravity,
                            file='phoenix/'+filename, column=column, weight=weight,
                            bolometric_ratio=ratio))
        arrays.append((wl, flux, weight))
    lo = max(wl[0] for wl, _, _ in arrays)
    hi = min(wl[-1] for wl, _, _ in arrays)
    if lo >= hi:
        raise ValueError('PHOENIX source spectra have no overlapping wavelength coverage')
    wavelength = np.unique(np.concatenate([np.array([lo, hi])] +
        [wl[(wl >= lo) & (wl <= hi)] for wl, _, _ in arrays]))
    flux = sum(weight * np.interp(wavelength, wl, f) for wl, f, weight in arrays)
    if not np.isfinite(flux).all() or np.any(flux < 0) or not np.any(flux > 0):
        raise ValueError('Invalid interpolated PHOENIX spectrum')
    manifest['stellar'] = config
    manifest.pop('system', None)
    manifest.setdefault('responses', {})
    files = manifest.setdefault('files', {})
    # Remove obsolete stellar sources from active provenance, retaining cached bytes.
    for name in list(files):
        if name.startswith('phoenix/') or name == 'stellar_spectrum.npz':
            del files[name]
    files.update(records)
    manifest['phoenix_interpolation'] = dict(
        method='linear surface flux in Teff, logg and [M/H]; no extrapolation',
        target=dict(temperature_K=t, logg_cgs=g, metallicity_dex=z),
        effective_target=effective,
        pinned_grid={key: value for key, value in
                     [('temperature_K', grid_teff), ('logg_cgs', grid_logg),
                      ('metallicity_dex', grid_metallicity)] if value is not None},
        temperature_bracket_K=[v for v, _ in temps],
        logg_bracket=[v for v, _ in gravities],
        metallicity_bracket_dex=[v for v, _ in metals],
        corners=corners, wavelength_coverage_um=[float(lo), float(hi)],
        wavelength_resampling='union of source grids restricted to common coverage')
    temp_path = root / 'stellar_spectrum.preparing.npz'
    np.savez(temp_path, wavelength_um=wavelength, surface_flux_W_m2_um=flux)
    temp_path.replace(root / 'stellar_spectrum.npz')
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'Stellar spectrum ready: Teff={effective["temperature_K"]:g} K, '
          f'logg={effective["logg_cgs"]:g}, [M/H]={effective["metallicity_dex"]:g}; '
          f'{len(corners)} corners; {lo:g}–{hi:g} microns.')
