"""Tenant policy loading."""
import copy
import json
from pathlib import Path

_CACHE = {}


def _merge(defaults, override):
    """Recursively merge override into defaults (lists replace lists)."""
    if isinstance(defaults, dict) and isinstance(override, dict):
        out = copy.deepcopy(defaults)
        for key, value in override.items():
            if key in out:
                out[key] = _merge(out[key], value)
            else:
                out[key] = copy.deepcopy(value)
        return out
    return copy.deepcopy(override)


def load_policy(root, tenant):
    root = Path(root)
    tenant_file = root / 'tenants' / (tenant + '.json')
    if not tenant_file.exists():
        raise KeyError(tenant)
    cache_key = str(root)
    if cache_key not in _CACHE:
        _CACHE[cache_key] = json.loads((root / 'defaults.json').read_text())
    defaults = _CACHE[cache_key]
    tenant_raw = json.loads(tenant_file.read_text())
    return _merge(defaults, tenant_raw)
