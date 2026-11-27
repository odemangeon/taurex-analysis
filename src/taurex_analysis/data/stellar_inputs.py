"""Read stellar metadata, with isolated support for historical input folders."""
import json
from pathlib import Path


def metadata_path(inputs):
    """Select stellar.json, or the original system.json for historical inputs."""
    inputs = Path(inputs)
    path = inputs / 'stellar.json'
    return path if path.exists() else inputs / 'system.json'


def read_metadata(inputs):
    """Return the input metadata and its corresponding manifest key."""
    path = metadata_path(inputs)
    return json.loads(path.read_text()), 'stellar' if path.name == 'stellar.json' else 'system'
