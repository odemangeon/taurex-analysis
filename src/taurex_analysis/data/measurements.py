import csv
from pathlib import Path
import numpy as np

def read_selection(path):
    """One group, band, or measurement ID per line; blank lines and # comments allowed."""
    selectors = [line.split('#', 1)[0].strip() for line in Path(path).read_text().splitlines()]
    selectors = [item for item in selectors if item]
    if not selectors:
        raise ValueError(f'No measurement selectors in {path}')
    return selectors

def identify_measurements(rows):
    """Copy rows and assign stable IDs, including catalogs predating IDs."""
    result = []
    seen = set()
    for original in rows:
        row = dict(original)
        identity = (row.get('measurement_id') or '').strip() or row['band']
        if identity in seen:
            raise ValueError(f'Duplicate measurement_id: {identity}; provide unique IDs for repeated bands')
        seen.add(identity)
        row['measurement_id'] = identity
        result.append(row)
    return result


def read_catalog(path):
    with open(path, newline='') as handle:
        return identify_measurements(csv.DictReader(handle))


def verify_measurements(path, saved):
    """Check only saved observations, independent of current selection metadata."""
    current = {row['measurement_id']: row for row in read_catalog(path)}
    for row in identify_measurements(saved):
        identity = row['measurement_id']
        if identity not in current:
            raise ValueError(f'Measurement missing from current catalog: {identity}')
        for key in ('band', 'wavelength_um', 'depth_ppm', 'sigma_ppm'):
            before, after = row[key], current[identity][key]
            if key != 'band':
                before, after = float(before), float(after)
            if before != after:
                raise ValueError(f'Measurement differs from saved retrieval: '
                                 f'{identity}.{key}: saved={before!r}, current={after!r}')


def read_measurements(path, bands=None):
    rows = read_catalog(path)
    selected_names = set()
    if bands is not None:
        for selector in bands:
            # Explicit group labels allow arbitrary unique IDs for future spectral bins.
            matches = {r['measurement_id'] for r in rows
                       if r['measurement_id'] == selector or r['band'] == selector or r.get('group', '').strip() == selector}
            if not matches:
                raise ValueError(f'Unknown or empty measurement selector: {selector}')
            selected_names.update(matches)

    selected = []
    for row in rows:
        flag = row.get('enabled', 'true').strip().lower()
        if flag not in ('true', 'false', '1', '0'):
            raise ValueError('enabled must be true/false or 1/0')
        if (bands is not None and row['measurement_id'] in selected_names) or (bands is None and flag in ('true', '1')):
            for key in ('wavelength_um', 'depth_ppm', 'sigma_ppm'):
                row[key] = float(row[key])
                if not np.isfinite(row[key]):
                    raise ValueError(f'Nonfinite {key}')
            if row['sigma_ppm'] <= 0 or row['wavelength_um'] <= 0:
                raise ValueError('Uncertainties and wavelengths must be positive')
            selected.append(row)
    if not selected:
        raise ValueError('No measurements selected')
    return sorted(selected, key=lambda row: row['wavelength_um'], reverse=True)
