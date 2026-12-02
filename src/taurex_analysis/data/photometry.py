"""Planet-independent stellar and detector integration context (no TauREx)."""
import csv
import json
from pathlib import Path
import numpy as np
from .response_library import response_directory, validate, validate_response_type

class PhotometryContext:
    def __init__(self, rows, inputs, responses_path=None):
        self.inputs = Path(inputs)
        from .stellar_inputs import read_metadata
        self.system, metadata_key = read_metadata(self.inputs)
        # Radius is supplied by the experiment; legacy direct callers retain their default.
        self.radius_ratio = self.system.get('radius_ratio_mean', float('nan')) if metadata_key == 'system' else float('nan')
        self.rows = rows
        self.grid = 1e4 / np.array([r['wavelength_um'] for r in rows])
        manifest = json.loads((self.inputs / 'manifest.json').read_text())
        if manifest[metadata_key] != self.system:
            raise ValueError('Stellar metadata changed: prepare a matching spectrum and manifest')
        star = np.load(self.inputs / 'stellar_spectrum.npz')
        self.star_wl = star['wavelength_um']
        self.star_flux = star['surface_flux_W_m2_um']
        self.responses_path = response_directory(self.inputs, responses_path)
        library_file = self.responses_path/'library.json'
        if library_file.exists():
            library = validate(self.responses_path)
            for name, meta in manifest['responses'].items():
                if name not in library['responses']:
                    raise ValueError(f'Response missing from bundle: {name} '
                                     f'(bundle: {self.responses_path})')
                if library['responses'][name] != meta:
                    raise ValueError(f'Response metadata differs from input manifest: {name}')
        self.band_integrals = {}
        responses = {}
        self.band_parents = {}
        for name, meta in manifest['responses'].items():
            wl, response = np.loadtxt(self.responses_path / f'{name}.csv', delimiter=',', skiprows=1).T
            if (not np.all(np.isfinite(wl)) or not np.all(np.isfinite(response))
                    or np.any(np.diff(wl) <= 0) or np.any(response < 0) or not np.any(response > 0)):
                raise ValueError(f'Invalid response: {name}')
            responses[name] = wl, response, meta
        if 'spectral_bins' in manifest:
            with (self.inputs / manifest['spectral_bins']).open(newline='') as handle:
                bins = list(csv.DictReader(handle))
            names = [b['band'] for b in bins]
            if len(set(names)) != len(names) or set(names) & responses.keys():
                raise ValueError('Spectral bin IDs must be unique and distinct from parent responses')
            selected = {row['band']: row for row in rows}
            for b in bins:
                if b['band'] not in selected:
                    continue
                self.band_parents[b['band']] = b['parent_response']
                wl, response, meta = responses[b['parent_response']]
                lo, hi = float(b['lower_um']), float(b['upper_um'])
                if not (wl[0] <= lo < hi <= wl[-1]):
                    raise ValueError(f"Invalid or uncovered bin boundaries: {b['band']}")
                if any(not lo < row['wavelength_um'] < hi for row in rows if row['band'] == b['band']):
                    raise ValueError(f"Measurement wavelength outside bin: {b['band']}")
                grid = np.r_[lo, wl[(wl > lo) & (wl < hi)], hi]
                # Integrate strictly between exact edges; padding with zero would
                # create artificial response ramps outside the bin.
                responses[b['band']] = grid, np.interp(grid, wl, response), meta
        # Keep the unweighted responses for diagnostics, including spectral bins
        # constructed above that deliberately have no individual CSV file.
        self.responses = {name: (wl, response) for name, (wl, response, _) in responses.items()}
        for name, (wl, response, meta) in responses.items():
            if wl[0] < self.star_wl[0] or wl[-1] > self.star_wl[-1]:
                raise ValueError(f'PHOENIX does not cover {name}')
            # Union retains stellar absorption structure AND response breakpoints.
            grid = np.unique(np.r_[wl, self.star_wl[(self.star_wl > wl[0]) & (self.star_wl < wl[-1])]])
            weight = np.interp(grid, wl, response)
            response_type = validate_response_type(meta)
            if response_type == 'photon':
                weight *= grid  # photon counting: lambda/(hc), common constants cancel
            denom = np.trapezoid(self.stellar_flux(grid)*weight, grid)
            if not np.isfinite(denom) or denom <= 0:
                raise ValueError('Invalid integrated stellar flux')
            self.band_integrals[name] = grid, weight, denom
        for row in rows:
            if row['band'] not in self.band_integrals:
                raise ValueError(f"Missing response for {row['band']}")

    def stellar_flux(self, wavelength):
        if np.min(wavelength) < self.star_wl[0] or np.max(wavelength) > self.star_wl[-1]:
            raise ValueError('Requested wavelengths exceed PHOENIX coverage')
        return np.interp(wavelength, self.star_wl, self.star_flux)

