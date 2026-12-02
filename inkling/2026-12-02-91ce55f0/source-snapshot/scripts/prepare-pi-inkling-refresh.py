"""Build coherent, immutable project snapshots sized for long Pi sessions."""
import hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ.get('INKLING_PI_OUT',str(ROOT/'results/pi-inkling-20261129')));OUT.mkdir(exist_ok=True)
os.environ['LOOM_KIT']=str(ROOT/'scripts/inkling-kit')
sys.path.insert(0,str(ROOT/'vendor/loom-skills/skills/loom-benchmark/scripts'))
from bench_common import Package
P=Package(os.environ.get('INKLING_PACKAGE',str(ROOT/'models/inkling-2e5ffb83-refresh200k')));T=ROOT/'scripts/pi-large-fixture';REF=ROOT/'scripts/pi-large-reference'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,indent=2)+'\n')
def policy(i,seed):
    n=i+seed
    d=dict(tenant_id=f'tenant-{i:04d}',retry=dict(base_ms=75+(n*37)%500,max_attempts=2+n%5),routing=dict(retry_queue=f'retry-{n%9:02d}-{i:04d}'),dedupe_ttl_ms=1500+(n%23)*1000,audit=dict(owner=f'Team-{n%17:02d}',region=['us-west','eu-central','ap-south'][n%3],service=f'webhook-{n%11:02d}',contract=f'DLV-{seed}-{i:05d}',revision=3,review_ticket=f'OPS-{10000+n}'),notes=dict(rollout=f'Policy revision 3 for tenant-{i:04d}; route failures according to this active JSON rather than archived operational conventions.',retry_contract=f'First delivery is attempt zero. The total delivery budget here is {2+n%5} attempts, including the current attempt. The configured client base delay is {75+(n*37)%500} milliseconds.',isolation=f'Tenant-{i:04d} receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt.'))
    if n%3==0:d['retry']['cap_ms']=1000+(n%11)*750
    if n%4==0:d['retry']['statuses']=[429,503]
    if n%5==0:d['retry']['safe_methods']=['GET','HEAD']
    if n%6==0:d['retry']['keyed_methods']=['POST']
    if n%7==0:d['routing']['dead_letter_queue']=f'dlq-{n%7:02d}-{i:04d}'
    return d
def eventlines(i):
    t=f'tenant-{i:04d}'
    return [dict(tenant=t,id=f'dlv-{i}-a',status=204,method='POST',attempt=0),dict(tenant=t,id=f'dlv-{i}-b',status=503,method='GET',attempt=1,retry_after=f'{(i%5+1)/10:.1f}'),dict(tenant=t,id=f'dlv-{i}-a',status=503,method='GET',attempt=1)]
def bundle(w):
    paths=[w/'README.md']+sorted((w/'delivery').glob('*.py'))+sorted((w/'tests').glob('*.py'))+[w/'policies/defaults.json']+sorted((w/'policies/tenants').glob('*.json'))+[w/'fixtures/events.jsonl']
    return '\n\n'.join('<repository-file path="'+str(p.relative_to(w))+'">\n'+p.read_text()+'\n</repository-file>' for p in paths)
manifest=[]
for target,seed in [(32000,101)]:
    d=OUT/str(target);w=d/'workspace'
    for name in ['delivery','tests','policies/tenants','fixtures','change_requests']:(w/name).mkdir(exist_ok=True,parents=True)
    for name in ['config.py','retry.py','store.py','engine.py','cli.py','__init__.py']:shutil.copyfile(T/name,w/'delivery'/name)
    shutil.copyfile(T/'README.md',w/'README.md');shutil.copyfile(T/'test_core.py',w/'tests/test_core.py')
    defaults=dict(retry=dict(base_ms=250,cap_ms=10000,max_attempts=5,statuses=[429,502,503,504],safe_methods=['GET','HEAD','OPTIONS','PUT','DELETE'],keyed_methods=['POST','PATCH']),dedupe_ttl_ms=60000,routing=dict(retry_queue='retry-default',dead_letter_queue='dead-default'),audit=dict(owner='Default Team',region='global',service='webhook-default'))
    save(w/'policies/defaults.json',defaults)
    events=[];n=0;tokens=0
    # Tokenize each complete snapshot every few tenants; never cut files or add unrelated padding.
    while tokens<target-1900 or n<2:
        for _ in range(4):
            save(w/'policies/tenants'/f'tenant-{n:04d}.json',policy(n,seed));events.extend(eventlines(n));n+=1
        (w/'fixtures/events.jsonl').write_text('\n'.join(json.dumps(e,separators=(',',':')) for e in events)+'\n')
        text=bundle(w);tokens=len(P.ids(text))
    (d/'project-context.md').write_text(text)
    (d/'oracle').mkdir(exist_ok=True);shutil.copyfile(T/'test_reference.py',d/'oracle/test_reference.py')
    (d/'phase2-materials').mkdir(exist_ok=True)
    shutil.copyfile(T/'change-02.md',d/'phase2-materials/change-02.md');shutil.copyfile(T/'test_cli.py',d/'phase2-materials/test_cli.py')
    for name in ['config','sessions']:(d/name).mkdir(exist_ok=True)
    source=ROOT/'results/inkling-ba82a23d-realworld/pi-unlimited'
    shutil.copyfile(source/'config/models.json',d/'config/models.json');shutil.copyfile(source/'config/settings.json',d/'config/settings.json');shutil.copyfile(source/'remaining-context.ts',d/'remaining-context.ts')
    config=json.loads((d/'config/models.json').read_text())
    for provider in config['providers'].values():
        for model in provider['models']:
            model.pop('samplingParams',None);model['name']='Inkling latest dev, repository sampling defaults'
    save(d/'config/models.json',config)
    extension=(d/'remaining-context.ts').read_text()
    extension=extension.replace('delete payload.max_completion_tokens;', r"""delete payload.max_completion_tokens;
    for (const key of ['temperature','top_p','top_k','min_p','seed','repeat_penalty','repetition_penalty','presence_penalty','frequency_penalty','typical_p','logit_bias']) delete payload[key];
    appendFileSync(process.env.PI_CODING_AGENT_DIR + '/../sampling-audit.jsonl', JSON.stringify({time: new Date().toISOString(), sampling_mode:'repository-default', transmitted_sampler_keys: Object.keys(payload).filter(k => ['temperature','top_p','top_k','min_p','seed'].includes(k))}) + '\n');
    appendFileSync(process.env.PI_CODING_AGENT_DIR + '/../provider-requests.jsonl', JSON.stringify(payload) + '\n');""")
    (d/'remaining-context.ts').write_text(extension)
    for args in [['init','-q'],['config','user.name','Loom Benchmark'],['config','user.email','benchmark@localhost'],['add','.'],['commit','-q','-m','Add broken multi-module delivery engine and policy fixtures']]:subprocess.run(['git','-C',str(w),*args],check=True)
    immutable=[p for root in ['policies','fixtures','tests'] for p in (w/root).rglob('*') if p.is_file()]+[w/'README.md']
    save(d/'immutable-initial.json',{str(p.relative_to(w)):sha(p) for p in immutable})
    def run(args,cwd,env,name):
        r=subprocess.run(args,cwd=cwd,env=env,capture_output=True,text=True,timeout=60);(d/name).write_text(r.stdout+r.stderr);return r.returncode
    env=os.environ.copy()|dict(PYTHONPATH=str(w),PROJECT_ROOT=str(w))
    baseline=run([sys.executable,'-m','unittest','discover','-s','tests','-v'],w,env,'baseline-core-tests.log')
    calibration=d/'calibration';shutil.copytree(w,calibration,ignore=shutil.ignore_patterns('.git','__pycache__'))
    for p in REF.glob('*.py'):shutil.copyfile(p,calibration/'delivery'/p.name)
    envcal=os.environ.copy()|dict(PYTHONPATH=str(calibration),PROJECT_ROOT=str(calibration))
    assert run([sys.executable,'-m','unittest','discover','-s','tests','-v'],calibration,envcal,'calibration-core.log')==0
    assert run([sys.executable,'-m','unittest','discover','-s',str((d/'oracle').resolve()),'-v'],calibration,envcal,'calibration-independent.log')==0
    shutil.copyfile(T/'test_cli.py',calibration/'tests/test_cli.py')
    assert run([sys.executable,'-m','unittest','discover','-s','tests','-v'],calibration,envcal,'calibration-cli.log')==0
    assert baseline!=0
    row=dict(target=target,directory=str(d.resolve()),tenant_files=n,fixture_events=len(events),snapshot_tokens=tokens,snapshot_sha256=sha(d/'project-context.md'),baseline_exit=baseline,calibration_passed=True)
    manifest.append(row);save(OUT/'manifest.json',manifest);print(json.dumps(row),flush=True)
print('PREPARE COMPLETE',flush=True)
