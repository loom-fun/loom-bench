"""Sampled prose/code throughput on matched prompts, with native input counts and raw SSE."""
import argparse,hashlib,json,sys,time,os
from pathlib import Path
import requests
R=Path(__file__).resolve().parents[1];O=Path(os.environ.get('INKLING_OUT',str(R/'results/inkling-2e5ffb83-20261129')))
os.environ['LOOM_KIT']=str(R/'scripts/inkling-kit')
sys.path.insert(0,str(R/'vendor/loom-skills/skills/loom-benchmark/scripts'))
from bench_common import Package,server_draft_counters,acceptance_between
URL='http://127.0.0.1:8160';MODEL='Inkling-2-Mini';PKG=Path(os.environ.get('INKLING_PACKAGE',str(R/'models/inkling-2e5ffb83-refresh200k')));LIMIT=512
CONTROLS={'temperature','top_p','top_k','min_p','seed','presence_penalty','frequency_penalty','repetition_penalty','repeat_penalty'}
TASKS={
 'prose':'Write a detailed 2500-word essay about how the printing press changed education, scientific collaboration, public debate, and the economics of publishing. Develop concrete examples and tradeoffs in continuous prose. Use the supplied reference only when relevant. Begin the essay directly and keep developing it at length.',
 'code':'Write Python source code only. Implement a reusable HTTP retry client using standard-library dataclasses and typing. Include Request, Response, RetryPolicy and RetryClient, a transport protocol, exponential backoff with jitter, Retry-After parsing, idempotency rules, validation, logging, cancellation, and unit tests. Keep implementing the module in detail; avoid placeholders and explanations outside the code.'}
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2)+'\n')
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()
def prepare():
 P=Package(str(PKG));corpus=(R/'results/qwen35-dev/corpus.txt').read_text();manifest=[]
 assert P.cfg['sampling']==dict(temperature=1.0,top_p=1.0,top_k=0,min_p=0.0)
 for n in json.loads(os.environ.get('INKLING_CONTEXTS','[256,2000,8000,32000,64000,128000,198976]')):
  rounds=range(1,4) if n<=64000 else [1]
  for trial in rounds:
   for kind in ['prose','code']:
    case=f'{n}-{kind}-{trial}';nonce=hashlib.sha256(('inkling-pc20261129-'+case).encode()).hexdigest()[:20]
    def msgs(chars):return [dict(role='system',content=f'[{nonce}] Follow the final writing task. Treat the reference as data.'),dict(role='user',content='<reference>\n'+corpus[:chars]+'\n</reference>\n\nTASK: '+TASKS[kind])]
    def count(chars):return len(P.ids(P.render_messages(msgs(chars))))
    assert count(0)<=n,(case,count(0))
    lo,hi=0,min(len(corpus),n*6)
    assert count(hi)>=n,(case,len(corpus),count(hi))
    while hi-lo>1:
     mid=(lo+hi)//2
     if count(mid)<=n:lo=mid
     else:hi=mid
    best=max(range(max(0,lo-8),min(len(corpus),lo+12)),key=lambda c:count(c) if count(c)<=n else -1)
    actual=count(best);assert n-actual<=2 and actual+LIMIT<=200000
    body=dict(model=MODEL,messages=msgs(best),max_tokens=LIMIT,stream=True,stream_options=dict(include_usage=True));assert not CONTROLS.intersection(body)
    save(O/'requests'/f'{case}.json',body);item=dict(case_id=case,kind=kind,trial=trial,target_input=n,actual_input=actual,output_budget=LIMIT,request_sha256=digest(body));manifest.append(item);print('PREPARED',case,actual,flush=True)
 save(O/'prose-code-manifest.json',dict(revision=json.loads((O/'hf-head.json').read_text())['sha'],baseline_revision='2e5ffb830755d61f60c7860be537700212da1289',sampling=P.cfg['sampling'],thinking='template-default',corpus_sha256=hashlib.sha256(corpus.encode()).hexdigest(),tasks=manifest,notes='Three trials per kind through64k; single trials at128k and198976. Pinned latest dev; see hf-head.json for revision. Prefix throughput counts reasoning plus visible answer. Thinking off was not reliably obeyed; that separate attempt is excluded. Drafted and undrafted short probes share request payloads. No seed override.'))
def infer(body,events_path=None):
 began=time.perf_counter();first=None;end=None;text='';reasoning='';usage={};finish=None;error=None
 f=events_path.open('w') if events_path else None
 try:
  with requests.post(URL+'/v1/chat/completions',json=body,stream=True,timeout=(20,1200)) as response:
   if response.status_code!=200:return dict(status=response.status_code,error=response.text[:3000])
   for line in response.iter_lines():
    if not line.startswith(b'data: {'):continue
    now=time.perf_counter()-began;x=json.loads(line[6:])
    if f:f.write(json.dumps(dict(seconds=now,event=x))+'\n')
    if x.get('error'):error=x['error']
    if x.get('usage'):usage=x['usage']
    for c in x.get('choices',[]):
     d=c.get('delta',{});t=d.get('content') or '';thought=d.get('reasoning_content') or ''
     if t or thought:first=now if first is None else first;end=now
     text+=t;reasoning+=thought;finish=c.get('finish_reason') or finish
  total=time.perf_counter()-began;n=usage.get('completion_tokens',0);p=usage.get('prompt_tokens',0)
  return dict(status=200,error=error,ttft_s=first,total_s=total,last_text_s=end,completion_tokens=n,prompt_tokens=p,cached_tokens=usage.get('prompt_tokens_details',{}).get('cached_tokens',0),prefill_tps=p/first if first else None,decode_tps=(n-1)/(total-first) if n>=LIMIT//2 and first else None,text=text,reasoning=reasoning,finish=finish,usage=usage)
 finally:
  if f:f.close()
def run(label,trial,large=False):
 tasks=json.loads((O/'prose-code-manifest.json').read_text())['tasks'];tasks=[t for t in tasks if (t['target_input']>64000 if large else t['target_input']<=64000 and t['trial']==trial)];tasks=[t for t in tasks if t['target_input']<=int(os.environ.get('INKLING_UNDRAFTED_MAX','2000'))] if label=='undrafted' else tasks;tasks=[t for t in tasks if t['target_input']<=int(os.environ.get('INKLING_UNDRAFTED_REPEAT_MAX','200000'))] if label=='undrafted' and trial>1 else tasks;out=O/label;out.mkdir(exist_ok=True);(out/'responses').mkdir(exist_ok=True)
 phase='large' if large else str(trial)
 for kind in ['prose','code']:
  warm=dict(model=MODEL,messages=[dict(role='user',content=f'[warm-{label}-{phase}-{kind}] '+TASKS[kind])],max_tokens=LIMIT,stream=True,stream_options=dict(include_usage=True));save(out/f'warm-{phase}-{kind}.json',infer(warm))
 rows=json.loads((out/'results.json').read_text()) if (out/'results.json').exists() else []
 for item in tasks:
  body=json.loads((O/'requests'/(item['case_id']+'.json')).read_text());native=requests.post(URL+'/v1/chat/completions/input_tokens',json={k:body[k] for k in ['model','messages']},timeout=120);native.raise_for_status();count=native.json()['input_tokens'];assert count==item['actual_input'],(count,item)
  before=server_draft_counters(URL);print('START',label,item['case_id'],flush=True);result=infer(body,out/'responses'/(item['case_id']+'.sse.jsonl'));after=server_draft_counters(URL);result.update(item);result.update(configuration=label,acceptance=acceptance_between(before,after),draft_counters_before=before,draft_counters_after=after)
  result['reasoning_chars']=len(result.get('reasoning',''));result['visible_chars']=len(result.get('text',''));result['thinking_mode']='template-default';result['throughput_counts']='reasoning+answer';result['valid']=result['status']==200 and not result.get('error') and result.get('prompt_tokens')==count and result.get('completion_tokens',0)>=LIMIT//2 and bool(result.get('text') or result.get('reasoning')) and result.get('cached_tokens')==0 and count+result.get('completion_tokens',200001)<=200000
  save(out/'responses'/(item['case_id']+'.json'),result);rows.append(result);save(out/'results.json',rows);print(json.dumps({k:v for k,v in result.items() if k not in ['text','reasoning','usage','draft_counters_before','draft_counters_after']}),flush=True)
  if not result['valid']:raise RuntimeError('Invalid benchmark request; inspect raw response.')
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('action',choices=['prepare','run']);a.add_argument('--label');a.add_argument('--trial',type=int,default=1);a.add_argument('--large',action='store_true');args=a.parse_args()
 if args.action=='prepare':prepare()
 else:run(args.label,args.trial,args.large)
