"""Configuration paths are relative to the JSON file, never the working directory."""
from copy import deepcopy
import json
from pathlib import Path
import numpy as np


def load(path):
    path = Path(path).resolve()
    config = json.loads(path.read_text())
    return resolve(config, path.parent)


def resolve(config, base):
    config = deepcopy(config)
    if 'filters_path' in config:
        raise ValueError('Use responses_path; filters_path is no longer supported')
    base = Path(base)
    def absolute(value):
        path = Path(value).expanduser()
        return str((base/path).resolve() if not path.is_absolute() else path.resolve())
    if config.get('schema_version') != 1:
        raise ValueError('Expected experiment schema_version 1')
    if config.get('model', {}).get('family') not in ('blackbody', 'atmosphere'):
        raise ValueError('Model family must be blackbody or atmosphere')
    config['inputs'] = absolute(config['inputs'])
    if 'responses_path' in config:
        config['responses_path'] = absolute(config['responses_path'])
    config['measurements'] = absolute(config.get('measurements', str(Path(config['inputs'])/'measurements.csv')))
    if not config.get('selection') or not all(isinstance(s, str) for s in config['selection']):
        raise ValueError('selection must contain measurement IDs or groups')
    model = config['model']
    if model['family'] == 'atmosphere':
        settings = model['settings']
        from .data.locations import resolve_datasets
        resolve_datasets(settings, base)
        settings['opacity_paths'] = [absolute(p) for p in settings['opacity_paths']]
        settings['cia_path'] = absolute(settings['cia_path'])
        if 'planet' not in settings:
            raise ValueError('Atmospheric models require model.settings.planet')
        settings['fit'] = {name: prior.get('bounds', [.001, 1.]) for name, prior in config['priors'].items()}
    if not config.get('priors'):
        raise ValueError('At least one fitted parameter is required')
    for name, prior in config['priors'].items():
        if prior['type'] == 'uniform':
            lo, hi = prior['bounds']
            if not np.isfinite([lo, hi]).all() or lo >= hi:
                raise ValueError(f'Invalid uniform prior: {name}')
        elif prior['type'] == 'gaussian':
            if not np.isfinite([prior['mean'], prior['sigma']]).all() or prior['sigma'] <= 0:
                raise ValueError(f'Invalid Gaussian prior: {name}')
        else:
            raise ValueError(f'Unsupported prior: {prior}')
    radius_ratio_value(config)
    sampler = config.setdefault('sampler', {'backend': 'nestle', 'settings': {}})
    settings = sampler.setdefault('settings', {})
    if int(settings.get('nlive', 600)) < 20 or settings.get('tol', .1) <= 0:
        raise ValueError('Require nlive >=20 and tol >0')
    config.setdefault('seed', 0)
    return config


def radius_ratio_value(config):
    """Return the fixed ratio or prior center used to initialize the model.

    Exactly one radius_ratio prior or model.fixed value is required. Gaussian
    priors initialize at their mean and uniform priors at their midpoint.
    """
    prior = config.get('priors', {}).get('radius_ratio')
    fixed = config['model'].get('fixed', {})
    if prior is not None and 'radius_ratio' in fixed:
        raise ValueError('radius_ratio must be either free in priors or fixed in model.fixed, not both')
    if prior is not None:
        value = prior['mean'] if prior['type'] == 'gaussian' else sum(prior['bounds']) / 2
    elif 'radius_ratio' in fixed:
        value = fixed['radius_ratio']
    else:
        raise ValueError('Specify priors.radius_ratio or model.fixed.radius_ratio in the experiment')
    if not np.isfinite(value) or value <= 0:
        raise ValueError('radius_ratio must have a positive finite fixed value or prior center')
    return float(value)
