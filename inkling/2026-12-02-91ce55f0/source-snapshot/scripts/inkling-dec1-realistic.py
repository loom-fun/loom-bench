"""Repeat the saved short realistic tasks with the current package and sampler."""
import importlib.util,json,hashlib,sys,os
from pathlib import Path
R=Path(__file__).resolve().parents[1]
s=importlib.util.spec_from_file_location('rw',R/'scripts/realworld-r7.py')
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
m.OUT=Path(os.environ['INKLING_OUT'])/'realistic-short';m.OUT.mkdir(exist_ok=True)
m.PKG=Path(os.environ['INKLING_PACKAGE']);m.REV=os.environ['INKLING_REVISION']
old=R/'results/inkling-2e5ffb83-default'
manifest=json.loads((old/'manifest.json').read_text())
manifest['tasks']=[a for a in manifest['tasks'] if a['requested_input']<=2000]
manifest.update(revision=m.REV,sampling_mode='repository-default',sampling_defaults=json.loads((m.PKG/'llm_config.json').read_text())['sampling'])
for item in manifest['tasks']:
    body=json.loads((old/'requests'/(item['case_id']+'.json')).read_text())
    assert not {'temperature','top_p','top_k','min_p','seed'}.intersection(body)
    assert hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()==item['request_sha256']
    m.save('requests/'+item['case_id']+'.json',body)
m.save('manifest.json',manifest)
m.run(int(sys.argv[1]))
