import json,copy
from pathlib import Path
def _merge(a,b):
    out=copy.deepcopy(a)
    for k,v in b.items():out[k]=_merge(out[k],v) if isinstance(v,dict) and isinstance(out.get(k),dict) else copy.deepcopy(v)
    return out
def load_policy(root,tenant):
    root=Path(root);p=root/'tenants'/(tenant+'.json')
    if not p.is_file():raise KeyError(tenant)
    return _merge(json.loads((root/'defaults.json').read_text()),json.loads(p.read_text()))
