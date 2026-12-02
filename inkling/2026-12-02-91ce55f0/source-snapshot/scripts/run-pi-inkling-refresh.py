"""Run real Pi sessions over full project snapshots; no artificial response cap."""
import hashlib,json,os,re,shutil,subprocess,sys,time,signal,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ.get('INKLING_PI_OUT',str(ROOT/'results/pi-inkling-20261129')));EXE='/home/sawan/.local/bin/pi';T=ROOT/'scripts/pi-large-fixture'
manifest=json.loads((OUT/'manifest.json').read_text());selection=json.loads((OUT/'selection.json').read_text()) if (OUT/'selection.json').exists() else {};manifest=[c for c in manifest if not selection or c['target'] in selection['run']];overall=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,indent=2)+'\n')
def test_counts(text):
 m=re.search(r'Ran (\d+) tests?',text);n=int(m.group(1)) if m else None;failed=re.search(r'FAILED \(([^)]+)\)',text);bad=sum(int(x) for x in re.findall(r'(?:failures|errors)=(\d+)',failed.group(1))) if failed else 0
 return dict(total=n,passed=n-bad if n is not None else None,failed=bad)
def evaluate(d,phase,immutable):
 w=d/'workspace';env=os.environ.copy()|dict(PYTHONPATH=str(w),PROJECT_ROOT=str(w));values={}
 for label,args in [('visible',[sys.executable,'-m','unittest','discover','-s','tests','-v']),('independent',[sys.executable,'-m','unittest','discover','-s',str(d/'oracle'),'-v'])]:
  try:r=subprocess.run(args,cwd=w,env=env,capture_output=True,text=True,timeout=90);text=r.stdout+r.stderr;rc=r.returncode
  except subprocess.TimeoutExpired:text='Test process exceeded 90 seconds';rc=124
  (d/f'phase-{phase}-{label}-tests.log').write_text(text);values[label]=dict(exit_code=rc,**test_counts(text))
 changed=[name for name,digest in immutable.items() if not (w/name).exists() or sha(w/name)!=digest]
 values['immutable_changes']=changed;values['passed']=not changed and all(values[k]['exit_code']==0 for k in ['visible','independent']);return values
def watch(p,d,phase):
 offset=0;thought='';last_tool=time.time();stopped=False
 while p.poll() is None:
  time.sleep(2)
  with (d/f'phase-{phase}.jsonl').open() as f:
   f.seek(offset)
   for line in f:
    try:e=json.loads(line)
    except ValueError:continue
    if e.get('type') in ['tool_execution_start','message_start']:
     thought='';last_tool=time.time()
    delta=e.get('assistantMessageEvent',{})
    if delta.get('type')=='thinking_delta':thought+=delta.get('delta','')
   offset=f.tell()
  # Stop sustained exact repetitive planning, never merely a slow prefill or long useful answer.
  chunks=re.split(r'[.!?\n]+',thought[-100000:]);counts=collections.Counter(x.strip() for x in chunks if len(x.strip())>=35)
  repeated=counts.most_common(1)
  phrase=thought.count('Now, let me think about')
  if time.time()-last_tool>120 and (phrase>=80 or repeated and repeated[0][1]>=40):
   (d/f'phase-{phase}-loop-thinking.txt').write_text(thought)
   save(d/f'phase-{phase}-loop-stop.json',dict(reason='Sustained repetitive thinking without tool progress',phrase_count=phrase,repeated_sentences=counts.most_common(12),seconds_without_tool=time.time()-last_tool,pid=p.pid))
   p.send_signal(signal.SIGINT);stopped=True;break
 if stopped:
  try:return p.wait(timeout=20)
  except subprocess.TimeoutExpired:p.terminate();return p.wait(timeout=20)
 return p.returncode

for case in manifest:
 d=Path(case['directory']);w=d/'workspace';env=os.environ.copy()
 for key in list(env):
  if key.endswith(('_API_KEY','_AUTH_TOKEN','_OAUTH_TOKEN')) or key in ['AWS_ACCESS_KEY_ID','AWS_SECRET_ACCESS_KEY','AWS_SESSION_TOKEN']:env.pop(key,None)
 env.update(PI_CODING_AGENT_DIR=str(d/'config'),PI_CODING_AGENT_SESSION_DIR=str(d/'sessions'),PI_OFFLINE='1',PI_TELEMETRY='0',NO_COLOR='1')
 base=[EXE,'--offline','--no-extensions','--no-mcp','--no-skills','--no-context-files','--no-prompt-templates','--extension',str(d/'remaining-context.ts'),'--provider','loom-local','--model','Inkling-2-Mini','--thinking','high','--tools','read,bash,edit,write','--mode','json','--print','--session-dir',str(d/'sessions')]
 immutable=json.loads((d/'immutable-initial.json').read_text());result=dict(target=case['target'],sampling_mode='repository-default',sampling_defaults=dict(temperature=1.0,top_p=1.0,top_k=0,min_p=0.0),revision=os.environ.get('INKLING_REVISION','2e5ffb830755d61f60c7860be537700212da1289'),snapshot_tokens=case['snapshot_tokens'],tenant_files=case['tenant_files'],fixture_events=case['fixture_events'],phases=[])
 print('START',case['target'],flush=True)
 for phase in [1,2]:
  if phase==1:
   prompt='Complete change request 01 in README.md: repair the multi-module delivery engine. The attached snapshot is the full initial project, including policy configurations and delivery fixtures used by tests. Files on disk are authoritative after edits. Trace the interactions across modules, run the tests, fix the implementation and verify it. Preserve public APIs. Do not change tests, policies, fixtures or documentation. Work only in this repository, do not access network or install dependencies. Use python3 -m unittest discover -s tests -v. Report your actual changes and test results.'
   args=base+['--name',f'Inkling default-sampling long project {case["target"]}',str('@'+str(d/'project-context.md')),prompt]
  else:
   shutil.copyfile(d/'phase2-materials/change-02.md',w/'change_requests/02-audit-cli.md');shutil.copyfile(d/'phase2-materials/test_cli.py',w/'tests/test_cli.py');shutil.copyfile(T/'test_cli_reference.py',d/'oracle/test_cli_reference.py')
   immutable.update({'change_requests/02-audit-cli.md':sha(w/'change_requests/02-audit-cli.md'),'tests/test_cli.py':sha(w/'tests/test_cli.py')})
   prompt='Continue in the same repository and session. Implement change request 02 in change_requests/02-audit-cli.md, including the new tests/test_cli.py. Complete the real batch audit CLI with correct cross-tenant state and summaries. Keep previous core behavior working. Run the full visible suite and a smoke test using fixtures/events.jsonl; fix issues you find. Do not modify tests, policies, fixtures, or documentation. Use the current files on disk, not stale versions from the initial snapshot. Work only in this repository, no network or package installations. Summarize implemented behavior and actual tests run.'
   args=base+['--continue',prompt]
  began=time.time();before=len((d/'request-limits.jsonl').read_text().splitlines()) if (d/'request-limits.jsonl').exists() else 0
  with (d/f'phase-{phase}.jsonl').open('w') as f,(d/f'phase-{phase}.stderr.log').open('w') as err:
   p=subprocess.Popen(args,cwd=w,env=env,stdout=f,stderr=err);save(d/'active-process.json',dict(pid=p.pid,phase=phase,began=began));rc=watch(p,d,phase)
  score=evaluate(d,phase,immutable);limits=[json.loads(s) for s in (d/'request-limits.jsonl').read_text().splitlines()] if (d/'request-limits.jsonl').exists() else []
  records=[];tools={};errors=[];stops=[]
  for line in (d/f'phase-{phase}.jsonl').read_text().splitlines():
   try:e=json.loads(line)
   except ValueError:continue
   if e.get('type')=='tool_execution_start':name=e.get('toolName');tools[name]=tools.get(name,0)+1
   if e.get('type')=='message_end' and e.get('message',{}).get('role')=='assistant':
    m=e['message'];records.append(m.get('usage',{}));stops.append(m.get('stopReason'))
    if m.get('errorMessage'):errors.append(m['errorMessage'])
  newlimits=limits[before:];row=dict(phase=phase,seconds=time.time()-began,exit_code=rc,first_request_input_tokens=newlimits[0]['input_tokens'] if newlimits else None,peak_input_tokens=max([l['input_tokens'] for l in newlimits] or [0]),minimum_output_allowance=min([l['max_tokens'] for l in newlimits] or [0]),model_requests=len(newlimits),tool_calls=tools,usage=records,stop_reasons=stops,api_errors=errors,evaluation=score)
  result['phases'].append(row);save(d/'result.json',result);save(OUT/'results.json',overall+[result]);print(json.dumps(row),flush=True)
  (d/f'phase-{phase}-patch.diff').write_text(subprocess.check_output(['git','diff','--','delivery','tests','README.md','policies','fixtures'],cwd=w,text=True))
  if rc!=0:break
 result['complete']=True;result['passed']=len(result['phases'])==2 and all(p['evaluation']['passed'] and p['exit_code']==0 for p in result['phases']);result['sessions']=[str(p) for p in (d/'sessions').rglob('*.jsonl')];save(d/'result.json',result);overall.append(result);save(OUT/'results.json',overall)
 if result['sessions']:
  with (d/'export.log').open('w') as f:subprocess.run([EXE,'--offline','--export',result['sessions'][-1],str(d/'session.html')],cwd=w,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=60)
 print('COMPLETE',case['target'],result['passed'],flush=True)
print('LONG PI COMPLETE',flush=True)
