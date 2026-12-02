"""Recommended-sampler speculative diagnostics, separate from headline benchmarks.

Only reproducibility diagnostics add a seed; depth probes retain unseeded sampling.
Do not wrap this script with repo-default-run, which would remove those controls.
"""
import copy, importlib.util, json, os, sys, time
from pathlib import Path

R = Path(__file__).resolve().parents[1]
O = Path(os.environ['INKLING_OUT'])
s = importlib.util.spec_from_file_location('pc', R/'scripts/inkling-refresh-prose-code.py')
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)
mode = sys.argv[1]
D = O/'speculation'/mode
D.mkdir(parents=True, exist_ok=True)
rows = []

def record(case, body, diagnostic):
    before = m.server_draft_counters(m.URL)
    started = time.time()
    print('START', mode, case, flush=True)
    m.save(D/(case+'.request.json'), body)
    result = m.infer(body, D/(case+'.sse.jsonl'))
    after = m.server_draft_counters(m.URL)
    result.update(case=case, mode=mode, diagnostic=diagnostic,
                  acceptance=m.acceptance_between(before, after),
                  counters_before=before, counters_after=after, started=started,
                  request_sha256=m.digest(body))
    result['valid'] = result.get('status') == 200 and not result.get('error') and result.get('completion_tokens', 0)>0
    m.save(D/(case+'.json'), result)
    rows.append(result)
    m.save(D/'results.json', rows)
    print(json.dumps({k:v for k,v in result.items() if k not in ['text','reasoning','usage']}), flush=True)
    if not result['valid']:
        raise RuntimeError('Invalid speculative diagnostic; inspect raw response')

def payload(n, kind='code'):
    return json.loads((O/'requests'/f'{n}-{kind}-1.json').read_text())

if mode == 'depth3':
    for trial in [1,2]:
        for n in [256,2000]:
            for kind in ['prose','code']:
                b=payload(n,kind)
                b['messages'][0]['content']=f'[deployment-depth3-{trial}] '+b['messages'][0]['content']
                record(f'deployment3-{n}-{kind}-{trial}',b,'deployment maximum depth3; automatic selection, default sampler')
    sys.exit(0)

if mode == 'on':
    # Fixed-depth controls test all compiled widths. These are diagnostic overrides,
    # not the automatic-depth configuration used for headline results.
    for trial in [1, 2]:
        for depth in [1, 7]:
            for n in [256, 2000]:
                for kind in ['prose','code']:
                    b = payload(n, kind)
                    b['messages'][0]['content'] = f'[depth-{trial}-{depth}] '+b['messages'][0]['content']
                    b['draft_depth'] = depth
                    record(f'depth{depth}-{n}-{kind}-{trial}', b, 'fixed-depth, unseeded, default sampler')

# Independent same-seed reruns and drafted/target comparisons. Temperature, top-p,
# top-k and penalties remain omitted, so the package still supplies its sampler.
for n, kind in [(256,'prose'), (256,'code'), (2000,'prose'), (2000,'code'),
                (48896,'prose'), (49152,'code'), (64000,'code')]:
    for repeat in ([1,2] if n<=2000 else [1]):
        b = payload(n, kind)
        b['seed'] = 20261202
        b['max_tokens'] = 1024 if n==48896 else 512
        record(f'seed-{n}-{kind}-{repeat}', b, 'same seed, repository sampler; boundary request may switch drafter mid-generation')

# Cancellation after real speculative work, followed by an ordinary request. Keep
# raw streamed events and native server status before and after disconnect.
if mode == 'on':
    import requests
    b = payload(2000)
    b['max_tokens'] = 8192
    b['messages'][0]['content'] = '[cancel-probe] '+b['messages'][0]['content']
    lines=[]
    with requests.post(m.URL+'/v1/chat/completions', json=b, stream=True, timeout=(20,120)) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if line.startswith(b'data: {'):
                lines.append(json.loads(line[6:]))
                if len(lines)>=64:
                    break
    snapshots=[]
    for _ in range(40):
        status=requests.get(m.URL+'/v1/status',timeout=10).json()
        snapshots.append(status)
        data=status.get('data',[])
        if data and data[0].get('loom',{}).get('status',{}).get('active_requests')==0:
            break
        time.sleep(.25)
    m.save(D/'cancellation.json',dict(request=b,events=lines,status=snapshots))
    b=payload(256)
    b['messages'][0]['content']='[post-cancel] '+b['messages'][0]['content']
    record('post-cancel',b,'recovery after streaming disconnect')

# Mixed-context cohorts are excluded by default at the user's request.
if os.environ.get('INKLING_INCLUDE_MIXED')=='1':
    # Simultaneous requests on both sides of the routing boundary. Counter deltas
    # belong to the whole batch here; assigning them to individual streams is invalid.
    from concurrent.futures import ThreadPoolExecutor
    batch = [(2000,'prose'),(48896,'prose'),(49152,'code'),(64000,'code')]
    before=m.server_draft_counters(m.URL)
    began=time.perf_counter()
    def concurrent(item):
        n,kind=item
        reference=next(r for r in rows if r['case']==f'seed-{n}-{kind}-1')
        b=json.loads((D/f'seed-{n}-{kind}-1.request.json').read_text())
        name=f'mixed-{n}-{kind}'
        m.save(D/(name+'.request.json'),b)
        r=m.infer(b,D/(name+'.sse.jsonl'))
        signature=lambda x:[x.get('text',''),x.get('reasoning',''),x.get('completion_tokens'),x.get('finish')]
        r.update(case=name,request_sha256=m.digest(b),identical_to_sequential=signature(r)==signature(reference))
        m.save(D/(name+'.json'),r)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(concurrent,batch))
    after=m.server_draft_counters(m.URL)
    m.save(D/'mixed-routing.json',dict(rows=results,seconds=time.perf_counter()-began,
        counters_before=before,counters_after=after,acceptance=m.acceptance_between(before,after),
        passed=all(r.get('status')==200 and not r.get('error') and r.get('completion_tokens',0)>=256 for r in results),
        exact_consistency_passed=all(r['identical_to_sequential'] for r in results)))

if mode=='on':
    import subprocess
    if not (O/'max-decode/summary.json').exists():
        subprocess.run([sys.executable,str(R/'scripts/repo-default-run.py'),str(R/'scripts/inkling-dec2-maxdecode.py')],check=True)
    # Retain initial failures, then distinguish a 1024-token budget truncation
    # from a completed wrong answer using an explicitly larger diagnostic budget.
    rs=json.loads((O/'realistic-short/results.json').read_text())
    grader=importlib.util.spec_from_file_location('rw',R/'scripts/realworld-r7.py')
    rw=importlib.util.module_from_spec(grader);grader.loader.exec_module(rw)
    retries=[]
    for r in rs:
        if not r['grade']['passed'] and r.get('finish')=='length':
            b=json.loads((O/'realistic-short/requests'/(r['case_id']+'.json')).read_text())
            b['max_tokens']=8192
            result=m.infer(b,D/(r['case_id']+'-budget8192.sse.jsonl'))
            result.update(case=r['case_id'],budget=8192,grade=rw.grade(r['family'],result.get('text','')))
            retries.append(result)
            m.save(D/'quality-budget-retries.json',retries)
