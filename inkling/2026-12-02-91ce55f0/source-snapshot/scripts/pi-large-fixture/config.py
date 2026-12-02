"""Tenant policy loading."""
import json
from pathlib import Path
_CACHE = {}
def load_policy(root, tenant):
    root=Path(root)
    if str(root) not in _CACHE:
        _CACHE[str(root)] = json.loads((root/'defaults.json').read_text())
    policy = _CACHE[str(root)]
    tenant_file=root/'tenants'/(tenant+'.json')
    if not tenant_file.exists(): raise KeyError(tenant)
    policy.update(json.loads(tenant_file.read_text()))
    return policy
