"""Focused long-prefix replay follow-up for observed batch/seed divergence."""
import importlib.util,json,os,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1];O=Path(os.environ['INKLING_OUT']);mode=sys.argv[1]
D=O/'speculation'/mode;F=D/'long-reuse';F.mkdir(exist_ok=True)
s=importlib.util.spec_from_file_location('pc',R/'scripts/inkling-refresh-prose-code.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
original={r['case']:r for r in json.loads((D/'results.json').read_text())}
rows=[]
def signature(r):return [r.get('reasoning',''),r.get('text',''),r.get('completion_tokens'),r.get('finish')]
for n in [49152,64000]:
 ref=original[f'seed-{n}-code-1'];body=json.loads((D/f'seed-{n}-code-1.request.json').read_text());previous=None
 for repeat in [1,2]:
  case=f'{n}-code-replay-{repeat}';print('START',mode,case,flush=True)
  before=m.server_draft_counters(m.URL);r=m.infer(body,F/(case+'.sse.jsonl'));after=m.server_draft_counters(m.URL)
  r.update(case=case,mode=mode,request_sha256=m.digest(body),acceptance=m.acceptance_between(before,after),identical_to_original=signature(r)==signature(ref),identical_to_previous=signature(r)==signature(previous) if previous else None,counters_before=before,counters_after=after)
  t=(ref.get('reasoning') or '')+(ref.get('text') or '');u=(r.get('reasoning') or '')+(r.get('text') or '')
  r['first_difference_character']=next((i for i,(a,b) in enumerate(zip(t,u)) if a!=b),min(len(t),len(u))) if t!=u else None
  m.save(F/(case+'.json'),r);rows.append(r);m.save(F/'results.json',rows);previous=r
  print(json.dumps({k:v for k,v in r.items() if k not in ['reasoning','text','usage','counters_before','counters_after']}),flush=True)
  if r.get('status')!=200 or r.get('error'):raise RuntimeError('Prefix replay failed')
