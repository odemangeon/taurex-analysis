"""Immutable, content-addressed instrument response bundles.

Spectral-bin definitions stay with observations. A bundle contains response
curves, source files and their detector conventions, never planetary inputs.
"""
import hashlib
import json
from pathlib import Path
import shutil
import warnings


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()



def validate_response_type(metadata):
    """Require one explicit convention for the supplied response curve."""
    if ('detector_type' in metadata or 'weighting' in metadata
            or metadata.get('response_type') not in ('photon', 'energy')):
        raise ValueError('Use response_type: photon or energy, without detector_type or weighting')
    return metadata['response_type']

def describe(inputs):
    inputs = Path(inputs)
    manifest = json.loads((inputs/'manifest.json').read_text())
    for metadata in manifest['responses'].values():
        validate_response_type(metadata)
    directory = inputs/'responses'
    paths = [directory/f'{name}.csv' for name in manifest['responses']]
    paths += [directory/f'{name}.xml' for name in manifest['responses']
              if (directory/f'{name}.xml').exists()]
    paths += [p for p in (directory/'source_files').rglob('*') if p.is_file()]
    files = {str(p.relative_to(directory)): digest(p) for p in sorted(paths)}
    metadata = {}
    for name, value in manifest.get('preparation_metadata', {}).items():
        name = name.removeprefix('responses/')
        if name not in files:
            continue
        if name in metadata and metadata[name] != value:
            raise ValueError(f'Conflicting preparation metadata for {name}')
        metadata[name] = value
    return dict(schema_version=1, responses=manifest['responses'], files=files,
                preparation_metadata=metadata)


def publish(inputs, library):
    """Copy a bundle once; an existing version must match byte for byte."""
    inputs, library = Path(inputs), Path(library).expanduser()
    description = describe(inputs)
    if not description['preparation_metadata']:
        warnings.warn(
            'Publishing response library with empty preparation_metadata: no source or '
            'processing metadata matched the published files. Add per-file entries '
            'under top-level preparation_metadata in manifest.json.',
            UserWarning, stacklevel=2)
    identity = hashlib.sha256(json.dumps(description, sort_keys=True).encode()).hexdigest()
    destination = library/f'responses-{identity[:16]}'
    if destination.exists():
        if json.loads((destination/'library.json').read_text()) != description:
            raise ValueError(f'Existing response version differs: {destination}')
        validate(destination)
        return destination
    destination.mkdir(parents=True)
    for name, expected in description['files'].items():
        source = inputs/'responses'/name
        target = destination/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if digest(target) != expected:
            raise ValueError(f'Response changed during publication: {source}')
    (destination/'library.json').write_text(json.dumps(description, indent=2)+'\n')
    validate(destination)
    return destination


def validate(directory):
    """Validate bundle contents before using its metadata or responses."""
    directory = Path(directory)
    description = json.loads((directory/'library.json').read_text())
    if 'responses' not in description:
        raise ValueError('Response library requires a responses mapping')
    if description.get('schema_version') != 1:
        raise ValueError('Unsupported response library schema')
    for metadata in description['responses'].values():
        validate_response_type(metadata)
    for name, expected in description['files'].items():
        if digest(directory/name) != expected:
            raise ValueError(f'Instrument responses content changed: {directory/name}')
    return description


def response_directory(inputs, responses_path=None):
    """Explicit config wins; local aliases support historical runs unchanged."""
    return Path(responses_path).expanduser() if responses_path is not None else Path(inputs)/'responses'


def refuse_linked_outputs(directory):
    """Preparation must not overwrite the shared snapshots via old aliases."""
    directory = Path(directory)
    if directory.is_symlink() or any(p.is_symlink() for p in directory.rglob('*')):
        raise ValueError('Input preparation would overwrite linked shared responses. '
                         'Prepare in a separate inputs directory, then publish a new response version.')


def prepare_response_manifest(inputs, library, bands):
    """Register named bundle responses in an inputs manifest without changing stars.

    inputs is the planet input directory; library is a published bundle path;
    bands contains exact parent/photometric response names, not measurement groups.
    Existing response entries are retained and must also belong to this bundle.
    """
    import numpy as np

    inputs, library = Path(inputs), Path(library).expanduser()
    description = validate(library)
    path = inputs / 'manifest.json'
    manifest = json.loads(path.read_text()) if path.exists() else {}
    selected = dict(manifest.get('responses', {}))
    for name in bands:
        if name not in description['responses']:
            raise ValueError(f'Unknown bundle response: {name}')
        selected[name] = description['responses'][name]
    for name, metadata in selected.items():
        if description['responses'].get(name) != metadata:
            raise ValueError(f'Existing response metadata differs from bundle: {name}')
        data = np.loadtxt(library / f'{name}.csv', delimiter=',', skiprows=1)
        if (data.ndim != 2 or data.shape[1] != 2 or len(data) < 2
                or not np.isfinite(data).all() or np.any(data[:, 0] <= 0)
                or np.any(np.diff(data[:, 0]) <= 0) or np.any(data[:, 1] < 0)
                or not np.any(data[:, 1] > 0)):
            raise ValueError(f'Invalid response: {name}')
        validate_response_type(metadata)
    manifest['responses'] = selected
    inputs.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2) + '\n')
    return path
