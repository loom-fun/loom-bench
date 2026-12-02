"""Export a GitHub-ready report and evidence snapshot; never runs inference.

Without --archive this only refreshes small tables/report files. --archive copies
the final evidence and produces a ZIP, and should be used after inference stops.
"""
import argparse,csv,hashlib,json,shutil,subprocess,sys,zipfile
from datetime import datetime,timezone
from pathlib import Path
R=Path(__file__).resolve().parents[1];O=R/'results/inkling-91ce55f0-20261202'
P=R/'results/pi-inkling-91ce55f0-20261202'
a=argparse.ArgumentParser();a.add_argument('--archive',action='store_true');args=a.parse_args()
D=R/'exports/inkling-dev-91ce55f0-20261202';D.mkdir(parents=True,exist_ok=True)
(D/'.gitignore').write_text('__pycache__/\n.venv/\n.env\n.cache/\n*.pyc\n*.pid\n*.port\n*.gguf\n*.gguf_file\n*.whl\n*.so\n')
(D/'.gitattributes').write_text('# Preserve checksummed artifact bytes across platforms.\n* -text\n')
def read(p,default=None):return json.loads(p.read_text()) if p.exists() else default
def write(p,x):p.write_text(json.dumps(x,indent=2)+'\n')
def jl(p):
 rows=[]
 if p.exists():
  for line in p.read_text().splitlines():
   try:rows.append(json.loads(line))
   except ValueError:pass
 return rows
subprocess.run([sys.executable,str(R/'scripts/report-inkling-dec2.py')],check=True,capture_output=True)
summary=read(O/'summary.json',{});validation=read(O/'validation.json',{})
cases=[]
for family,path in [('drafted',O/'current/results.json'),('undrafted',O/'undrafted/results.json'),('max-decode-default',O/'max-decode/results.json'),('max-decode-low-effort',O/'max-decode-low-effort/results.json'),('realistic-short',O/'realistic-short/results.json')]+[(f'spec-{k}',O/'speculation'/k/'results.json') for k in ['on','off','depth3']]+[(f'spec-reuse-{k}',O/'speculation'/k/'long-reuse/results.json') for k in ['on','off']]+[('quality-budget-retry',O/'speculation/on/quality-budget-retries.json')]:
 for row in read(path,[]):
  keep={k:v for k,v in row.items() if k not in ['text','reasoning','content','reasoning_content','event_times_s','events']}
  keep.setdefault('reasoning_chars',len(row.get('reasoning',row.get('reasoning_content','')) or ''))
  keep.setdefault('visible_chars',len(row.get('text',row.get('content','')) or ''))
  keep.update(suite=family,source=str(path.relative_to(R)))
  cases.append(keep)
write(D/'results.json',dict(schema_version=1,revision=summary.get('revision'),complete=validation.get('complete',False),exported_at=datetime.now(timezone.utc).isoformat(),sampling=read(O/'llm_config.json')['sampling'],validation=validation,aggregates=summary.get('aggregates',[]),cases=cases,standard=summary.get('standard',[]),concurrency=summary.get('c4',{}),max_decode=summary.get('max_decode',[]),max_decode_low_effort=summary.get('max_decode_low_effort',[]),pi=summary.get('pi',{}),repeatability=summary.get('repeatability',[]),speculative_equivalence=summary.get('speculative_equivalence',[])))
fields=['suite','case','configuration','phase','trial','kind','input_tokens','cached_tokens','output_tokens','output_budget','prefill_tps','ttft_s','decode_tps','acceptance','reasoning_chars','visible_chars','reasoning_effort','finish','http_status','measurement_valid','grade_passed','request_sha256','source']
with (D/'results.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
 for r in cases:
  x={k:r.get(k,'') for k in fields};x.update(case=r.get('case_id',r.get('case','')),kind=r.get('kind',r.get('family','')),input_tokens=r.get('prompt_tokens',''),output_tokens=r.get('completion_tokens',''),output_budget=r.get('budget',r.get('output_budget','')),acceptance=r.get('acceptance',r.get('draft_acceptance','')),http_status=r.get('status',''),measurement_valid=r.get('valid',r.get('eligible',r.get('token_count_valid',''))),grade_passed=r.get('grade',{}).get('passed',''))
  w.writerow(x)
af=['configuration','input','kind','trials','prefill','decode','acceptance']
with (D/'summary.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=af);w.writeheader();w.writerows(summary.get('aggregates',[]))
with (D/'concurrency.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=['configuration','trial','aggregate_tps','acceptance']);w.writeheader()
 for mode,rs in summary.get('c4',{}).items():
  for i,r in enumerate(rs,1):w.writerow(dict(configuration=mode,trial=i,aggregate_tps=r['agg_tps'],acceptance=r.get('acceptance','')))
with (D/'standard.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=['session','metric','input_tokens','tokens_per_second']);w.writeheader()
 for i,r in enumerate(summary.get('standard',[]),1):
  for k in ['decode_tps','decode_tps_2k','decode_tps_32k']:
   if r.get(k):w.writerow(dict(session=i,metric=k,input_tokens='',tokens_per_second=r[k]))
  for p in r.get('prefill',[])+r.get('prefill_long',[]):w.writerow(dict(session=i,metric='prefill_tps',input_tokens=p['prompt_tokens'],tokens_per_second=p['prefill_tps']))
with (D/'pi.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=['stage','seconds','peak_input','requests','visible_passed','visible_total','independent_passed','independent_total','passed']);w.writeheader()
 for r in summary.get('pi',{}).get('phases',[]):
  e=r['evaluation'];w.writerow(dict(stage=r['phase'],seconds=r['seconds'],peak_input=r.get('peak_input_tokens'),requests=r.get('model_requests'),visible_passed=e['visible']['passed'],visible_total=e['visible']['total'],independent_passed=e['independent']['passed'],independent_total=e['independent']['total'],passed=e['passed']))
write(D/'environment.json',dict(revision=read(O/'hf-head.json')['sha'],sdk=read(O/'sdk.json'),hardware=read(O/'hardware.json'),sampling=read(O/'llm_config.json')['sampling'],scope=read(O/'test-scope.json'),deployment=read(R/'models/inkling-91ce55f0-200k/model.json'),parameter_identities=read(O/'asset-identity.json')))
status='FINAL — suite finished' if validation.get('complete') else 'INTERIM — suite still running'
intro=f'''# Inkling-2-Mini dev benchmark export

**Status: {status}.** Pinned revision `{summary.get('revision')}`.

- [Full benchmark report](REPORT.md): prefill, TTFT, decode, context sweep, speculative controls, code/math search, concurrency and Pi tests.
- [Per-request CSV](results.csv) and [aggregate CSV](summary.csv).
- [Standard sessions](standard.csv), [four-stream concurrency](concurrency.csv), and [Pi stages](pi.csv).
- [Machine-readable results](results.json) and [environment / model identities](environment.json).
- [How to use this export](REPRODUCING.md).

Rates are tokens/second; TTFT is seconds. Recommended sampling is temperature 1.0, top-p 1.0, top-k 0, min-p 0. Headline tests use default high thinking and adaptive speculation. Low-effort and seeded/fixed-depth diagnostics are labeled separately. Native generated counts include reasoning. Mixed-context batches are excluded at the user’s request. Partial/truncated outputs are retained and do not imply correct completed code or math. This is a local Strix Halo benchmark, not a model-card reproduction or proof of absence of regressions.

No model weights, SDK executables, credentials or package caches are included. The final archive includes generated benchmark prompts, model responses, measurement logs, hardware metadata and a source snapshot. Results remain provisional until all sections finish. Exact speculative-equivalence outcomes are independent of measurement-protocol validation.
'''
(D/'README.md').write_text(intro)
(D/'REPORT.md').write_text((O/'report.md').read_text().replace('](scripts/','](source-snapshot/scripts/'))
(D/'REPRODUCING.md').write_text('''# Reading and reproducing the evidence

Upload the contents of this directory to a GitHub repository to browse the Markdown and CSV files, or attach the ZIP to a release. The export does not create a repository or publish anything.

`results.csv` has one row per request and points to its original relative source. `summary.csv` contains exact-context medians and sample counts. JSON retains validation, speculative counter deltas, the SDK identity, pinned deployment, quality grades and Pi outcomes. Raw streamed events and generated text remain in `results/` in the final archive. `SHA256SUMS` covers every packaged file except the checksum list itself.

The full report uses project-relative evidence links. The final archive preserves those paths; an interim tables-only export may not contain the linked raw evidence yet. Historical comparison details are identified by their saved revision and are not fresh inference.

The source snapshot is an audit trail of the runner and helpers, not a turnkey SDK installer. It retains the original project layout and paths; adjust the project root and install the recorded SDK/tools before rerunning. The HF model revision and verified parameter identities are in `environment.json`. Download weights with native `loom-fetch`; weights and runtime binaries are intentionally absent. Generated request JSON files allow exact prompt replay on a separately prepared server. Keep recommended sampling controls omitted for default tests; preserve explicit seeds/depth/effort only for the labeled diagnostics.

Only benchmark-generated Pi fixtures and traces are exported, not user agent configuration or credentials. No inference is rerun by the export script. Rebuild the package from the original project after tests finish:

```bash
runtime/.tools/bin/python scripts/export-inkling-dec2.py --archive
```
''')
if args.archive:
 if not validation.get('complete'):raise SystemExit('Refusing to label an unfinished suite as a final archive; refresh tables without --archive.')
 def ignore(directory,names):return [n for n in names if n in ['.git','__pycache__','calibration','config'] or n.startswith('mixed') or n.endswith(('.pyc','.pid','.port'))]
 for src in [O,P]:shutil.copytree(src,D/src.relative_to(R),dirs_exist_ok=True,ignore=ignore)
 # Preserve the old comparison report and its numerical evidence without bundling
 # every historical run or its old Pi session.
 old=R/'results/inkling-c7f373c1-20261201'
 for rel in ['perf.jsonl','sdk.json','current/results.json']:
  src=old/rel
  if src.exists():
   dest=D/src.relative_to(R);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
 deployment=R/'models/inkling-91ce55f0-200k/model.json';dest=D/deployment.relative_to(R);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(deployment,dest)
 names=['inkling-dec2-reuse.py','run-inkling-dec2.sh','inkling-dec2-spec.py','inkling-dec2-maxdecode.py','inkling-dec2-telemetry.py','report-inkling-dec2.py','export-inkling-dec2.py','repo-default-run.py','inkling-refresh-prose-code.py','inkling-dec1-realistic.py','prepare-pi-inkling-refresh.py','run-pi-inkling-refresh.py','realworld-r7.py','realworld-code-check.py']
 for name in names:
  src=R/'scripts'/name;dest=D/'source-snapshot/scripts'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
 for name in ['pi-large-fixture','pi-large-reference','inkling-kit']:
  shutil.copytree(R/'scripts'/name,D/'source-snapshot/scripts'/name,dirs_exist_ok=True,ignore=ignore)
 for name in ['loom-benchmark','loom-setup']:
  src=R/'vendor/loom-skills/skills'/name;dest=D/'source-snapshot/vendor/loom-skills/skills'/name
  shutil.copytree(src/'scripts',dest/'scripts',dirs_exist_ok=True,ignore=ignore)
  shutil.copy2(src/'SKILL.md',dest/'SKILL.md')
  if (src/'data').exists():shutil.copytree(src/'data',dest/'data',dirs_exist_ok=True,ignore=ignore)
 for name in ['LICENSE','THIRD_PARTY_NOTICES.md']:
  src=R/'vendor/loom-skills'/name;dest=D/'source-snapshot/vendor/loom-skills'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
 src=R/'downloads/inkling-template.jinja';dest=D/'source-snapshot/downloads'/src.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
 forbidden=[p for p in D.rglob('*') if p.is_file() and p.suffix in ['.gguf','.whl','.so','.exe']]
 if forbidden:raise RuntimeError('Unexpected model/runtime binary in export: '+str(forbidden))
 paths=sorted(p for p in D.rglob('*') if p.is_file() and p.name!='SHA256SUMS')
 (D/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(D))+'\n' for p in paths))
 archive=D.with_suffix('.zip')
 with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for p in sorted(D.rglob('*')):
   if p.is_file():z.write(p,Path(D.name)/p.relative_to(D))
 archive_sha=hashlib.sha256(archive.read_bytes()).hexdigest()
 archive.with_suffix('.zip.sha256').write_text(archive_sha+'  '+archive.name+'\n')
 print(json.dumps(dict(directory=str(D),archive=str(archive),files=len(paths)+1,zip_bytes=archive.stat().st_size,sha256=archive_sha)))
else:print(json.dumps(dict(directory=str(D),status=status,cases=len(cases))))
