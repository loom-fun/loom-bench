"""Generate the December 2 Inkling dev report from saved measurements only."""
import hashlib,json,statistics
from pathlib import Path
R=Path(__file__).resolve().parents[1]
O=R/'results/inkling-91ce55f0-20261202'
OLD=R/'results/inkling-c7f373c1-20261201'
PI=R/'results/pi-inkling-91ce55f0-20261202/32000'
def read(p,default=None):
 return json.loads(p.read_text()) if p.exists() else default
def jl(p):
 rows=[]
 if p.exists():
  for line in p.read_text().splitlines():
   try:rows.append(json.loads(line))
   except ValueError:pass
 return rows
def med(xs):return statistics.median(xs) if xs else None
def fmt(x,n=2):return f'{x:,.{n}f}' if isinstance(x,(float,int)) else '—'
def sha(x):return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()
def signature(r):return [r.get('text',''),r.get('reasoning',''),r.get('completion_tokens'),r.get('finish')]
manifest=read(O/'prose-code-manifest.json',{})
rev=read(O/'hf-head.json')['sha'];cfg=read(O/'llm_config.json');sdk=read(O/'sdk.json')
groups={k:read(O/k/'results.json',[]) for k in ['current','undrafted']}
perf=jl(O/'perf.jsonl');previous=jl(OLD/'perf.jsonl')
real=read(O/'realistic-short/results.json',[]);pi=read(PI/'result.json',{})
audit=jl(O/'sampling-audit.jsonl');wire={r['request_sha256'] for r in audit}
controls={'temperature','top_p','top_k','min_p','seed','repeat_penalty','repetition_penalty','presence_penalty','frequency_penalty','typical_p','logit_bias'}
aggs=[];checks=[]
for name,rows in groups.items():
 for r in rows:
  body=read(O/'requests'/(r['case_id']+'.json'))
  checks.append(dict(configuration=name,case=r['case_id'],valid=r.get('valid',False),wire=sha(body)==r['request_sha256'] and sha(body) in wire,default_sampler=not controls.intersection(body),automatic_depth='draft_depth' not in body))
 for n in sorted({r['target_input'] for r in rows}):
  for kind in ['prose','code']:
   rs=[r for r in rows if r['target_input']==n and r['kind']==kind and r.get('valid')]
   aggs.append(dict(configuration=name,input=n,kind=kind,trials=len(rs),prefill=med([r['prefill_tps'] for r in rs]),decode=med([r['decode_tps'] for r in rs]),acceptance=med([r['acceptance'] for r in rs if r.get('acceptance') is not None])))
def cell(name,n,kind,key):return next((a[key] for a in aggs if a['configuration']==name and a['input']==n and a['kind']==kind),None)
def c4(kind):
 paths=sorted(O.glob('c4-undrafted-*.log' if kind=='undrafted' else 'c4-[123].log'))
 return [r for p in paths for r in jl(p) if 'agg_tps' in r]
spec={k:read(O/'speculation'/k/'results.json',[]) for k in ['on','off']}
by={k:{r['case']:r for r in rs} for k,rs in spec.items()}
equiv=[];repeat=[]
for case,a in by['on'].items():
 if case.startswith('seed-') and case in by['off']:
  b=by['off'][case]
  ta=(a.get('reasoning') or '')+(a.get('text') or '');tb=(b.get('reasoning') or '')+(b.get('text') or '')
  first=next((i for i,(x,y) in enumerate(zip(ta,tb)) if x!=y),min(len(ta),len(tb))) if ta!=tb else None
  equiv.append(dict(case=case,identical=signature(a)==signature(b),drafted_tokens=a.get('completion_tokens'),undrafted_tokens=b.get('completion_tokens'),acceptance=a.get('acceptance'),first_difference_character=first,drafted_fragment=ta[max(0,(first or 0)-30):(first or 0)+80] if first is not None else None,undrafted_fragment=tb[max(0,(first or 0)-30):(first or 0)+80] if first is not None else None))
for mode,rs in by.items():
 for case,a in rs.items():
  if case.startswith('seed-') and case.endswith('-1'):
   b=rs.get(case[:-1]+'2')
   if b:repeat.append(dict(mode=mode,case=case[:-2],identical=signature(a)==signature(b)))
limits=jl(PI/'request-limits.jsonl');payloads=jl(PI/'provider-requests.jsonl')
expected={'current':len(manifest.get('tasks',[])),'undrafted':sum(t['trial']==1 or t['target_input']<=2000 for t in manifest.get('tasks',[]))}
validation=dict(complete=(O/'complete').exists(),expected_per_configuration=expected,actual_counts={k:len(v) for k,v in groups.items()},cases=checks,
 sampler_overrides=sum(bool(r['transmitted_sampler_keys']) for r in audit),pi_requests=len(payloads),pi_sampler_overrides=sum(bool(controls.intersection(r)) for r in payloads),
 pi_budgets_valid=bool(limits) and len(limits)==len(payloads) and all(r['input_tokens']+r['max_tokens']==200000 and b['max_tokens']==r['max_tokens'] for r,b in zip(limits,payloads)))
validation['passed']=bool(expected['current']) and validation['complete'] and all(len(rs)==expected[k] for k,rs in groups.items()) and all(all(r[k] for k in ['valid','wire','default_sampler','automatic_depth']) for r in checks) and validation['sampler_overrides']==validation['pi_sampler_overrides']==0 and validation['pi_budgets_valid'] and len(perf)==6 and all(len(c4(k))==3 for k in ['drafted','undrafted'])
validation['undrafted_proposals_zero']=bool(groups['undrafted']) and all(r['draft_counters_after'].get('draft_proposed_tokens',0)==r['draft_counters_before'].get('draft_proposed_tokens',0) for r in groups['undrafted'])
validation['speculative_repeatability_passed']=len(repeat)==8 and all(r['identical'] for r in repeat)
validation['exact_seeded_equivalence_passed']=len(equiv)==11 and all(r['identical'] for r in equiv)
validation['case_sets_match']=all(len(groups[k])==len({r['case_id'] for r in groups[k]}) and {r['case_id'] for r in groups[k]}=={t['case_id'] for t in manifest.get('tasks',[]) if k=='current' or t['trial']==1 or t['target_input']<=2000} for k in groups)
validation['standard_valid']=len(perf)==6 and all(sum(bool(r.get(k)) for r in perf)==3 for k in ['decode_tps','decode_tps_2k','decode_tps_32k'])
validation['c4_valid']=all(len(c4(k))==3 and all(len(r.get('per_stream_tokens',[]))==4 and all(n==400 for n in r['per_stream_tokens']) and r['agg_tps']>0 for r in c4(k)) for k in ['drafted','undrafted'])
validation['passed']=validation['passed'] and validation['undrafted_proposals_zero']
validation['passed']=validation['passed'] and validation['case_sets_match'] and validation['standard_valid'] and validation['c4_valid']
(O/'validation.json').write_text(json.dumps(validation,indent=2)+'\n')
L=[]
def add(x=''):L.append(x+'\n')
def table(head,rows):
 add('| '+' | '.join(head)+' |\n| '+' | '.join('---' for _ in head)+' |\n'+'\n'.join('| '+' | '.join(str(v).replace('|','\\|').replace('\n',' ') for v in row)+' |' for row in rows))
add('# Inkling-2-Mini dev benchmarks — December 2, 2026')
add(f'Pinned [dev revision `{rev[:8]}`](https://huggingface.co/loom-fun/unsloth-Inkling-2-Mini-loom/tree/{rev}): `{rev}`. '+('Suite complete.' if validation['complete'] else '**Partial suite; measurements still in progress.**'))
add('## Setup and protocol')
add('Ryzen AI Max+ 395, Radeon 8060S gfx1151, 128 GB shared RAM; native Loom SDK **0.3.0**, source `'+sdk['hrx_system_sha']+'`. Same SDK, buffered file parameter mode, fixed backing and active wait as the December 1 run. A 96 GiB systemd memory limit and no swap apply to the entire benchmark scope. Four serving rows, prefill capacity 6,144; only the published context capacity is reduced to **200,000 total input plus output tokens**. No llama.cpp baseline rerun. Hardware telemetry covers this run from startup.')
add('**Recommended sampler: temperature 1.0, top-p 1.0, top-k 0, min-p 0.0.** Headline tests omit sampling controls, seed, penalties and per-request draft depth. HTTP boundary audits retain hashes of transmitted requests. Default high thinking is preserved. Explicit seeds appear only in the separate repeatability/equivalence diagnostics; their sampler remains the repository default. Fixed-width diagnostics explicitly set draft_depth and are separate from automatic-depth results.')
add('**The default speculative method changed:** DFlash2 below position **49,152**, bundled DSpark at/above 49,152, maximum depth **7**, automatic context/concurrency/acceptance selection. Source `llm_config.json` identifies `dual_dflash2=true`; the secondary weight is `dflash2-inco-Q8_0.gguf`. The previous run used Intuit/bundled dual DSpark with a 36,864 boundary and depth 3. Some model-card capability text still describes the older setup. The package SDK pin also remains 0.2.0, although current exported programs and the card’s measured evidence require the installed 0.3 runtime. Config, source and verified assets are saved.')
add('## Standard throughput and saved previous run')
add('Tok/s; medians of three short and three long sessions, with untimed warmups. Native token counts include reasoning. These compare complete published setups; changes to speculative method and depth are part of the update. Unseeded trajectories differ.')
table(['Decode workload','December 1','Latest dev','Latest samples'],[[k,fmt(med([r[k] for r in previous if r.get(k)])),fmt(med([r[k] for r in perf if r.get(k)])),', '.join(fmt(r[k]) for r in perf if r.get(k))] for k in ['decode_tps','decode_tps_2k','decode_tps_32k']])
pp={}
for r in perf:
 for p in r.get('prefill',[])+r.get('prefill_long',[]):
  n=min([1000,2000,8000,16000,32000],key=lambda n:abs(n-p['prompt_tokens']));pp.setdefault(n,[]).append(p)
table(['Nominal context','Actual input range','Prefill tok/s'],[[f'{n:,}',f"{min(r['prompt_tokens'] for r in rs):,}–{max(r['prompt_tokens'] for r in rs):,}",fmt(med([r['prefill_tps'] for r in rs]),1)] for n,rs in sorted(pp.items())])
add('## Exact-context prefill, decode and undrafted controls')
add('Each request uses a fresh prefix nonce and a byte-matched saved task, native/local tokenizer agreement, zero cached prompt tokens, and a 512-token generation budget. The default speculative deployment has three trials per task through 64k; one per task at 128k and 198,976. The depth-zero control covers every context, with three trials through 2k and one above 2k. Long undrafted controls therefore have greater uncertainty. Input/TTFT is client prefill throughput; decode=(native generated tokens−1)/(wall−TTFT). These are task-conditioned generation prefixes; a reasoning-only prefix is not a completed essay or runnable program. The 48,896 input requests can cross the 49,152 routing boundary during generation. No 1M tests were run.')
table(['Input','Prose prefill','Prose decode','Code prefill','Code decode','Undrafted prose','Undrafted code','Trials/type drafted / undrafted'],[[f'{n:,}',fmt(cell('current',n,'prose','prefill'),1),fmt(cell('current',n,'prose','decode')),fmt(cell('current',n,'code','prefill'),1),fmt(cell('current',n,'code','decode')),fmt(cell('undrafted',n,'prose','decode')),fmt(cell('undrafted',n,'code','decode')),str(cell('current',n,'prose','trials'))+' / '+str(cell('undrafted',n,'prose','trials'))] for n in sorted({r['target_input'] for r in groups['current']})])
table(['Input','Prose acceptance','Code acceptance','Undrafted prose prefill','Undrafted code prefill'],[[f'{n:,}',fmt(cell('current',n,'prose','acceptance'),3),fmt(cell('current',n,'code','acceptance'),3),fmt(cell('undrafted',n,'prose','prefill'),1),fmt(cell('undrafted',n,'code','prefill'),1)] for n in sorted({r['target_input'] for r in groups['current']})])
for name,rs in groups.items():
 add(f"{name}: {sum(r.get('visible_chars')==0 and r.get('reasoning_chars',0)>0 for r in rs)}/{len(rs)} prefixes contain reasoning only. Acceptance is accepted/proposed counter deltas over one sequential request, not inferred selected depth. Depth-zero proposal deltas must stay zero.")
add('### Saved December 1 context comparison')
add('Matched saved task payloads, sampler, SDK0.3/file mode and 6,144 prefill capacity. The published speculative setup changed from dual DSpark/depth3 to DFlash2+DSpark/depth7. These compare complete deployment updates, not an isolated target-weight change. Long endpoints have one trial per task on each revision; small differences are uncertain.')
oldrows=read(OLD/'current/results.json',[])
table(['Input','Task','Previous prefill','Latest prefill','Previous decode','Latest decode'],[[f'{n:,}',kind,fmt(med([r['prefill_tps'] for r in oldrows if r['target_input']==n and r['kind']==kind]),1),fmt(cell('current',n,kind,'prefill'),1),fmt(med([r['decode_tps'] for r in oldrows if r['target_input']==n and r['kind']==kind])),fmt(cell('current',n,kind,'decode'))] for n in sorted({r['target_input'] for r in oldrows}) for kind in ['prose','code']])
add('## Thorough speculative diagnostics')
add('Per-request overrides test depth1 and full-depth7 at 256 and 2k input for both task types, two trials per combination, with unseeded repository sampling. A separate deployment caps maximum depth at3 and repeats those short tasks with automatic selection. Source inspection shows per-request values >=2 mean full deployment depth, so requesting3 against the depth7 deployment would not be a valid depth3 test. Actual selected epoch widths are not exported by the counters.')
depth=spec['on']
table(['Requested depth','Input','Task','Trials','Decode median','Acceptance median'],[[d,n,k,len(rs),fmt(med([r['decode_tps'] for r in rs if r.get('decode_tps')])),fmt(med([r['acceptance'] for r in rs if r.get('acceptance') is not None]),3)] for d in [1,7] for n in [256,2000] for k in ['prose','code'] if (rs:=[r for r in depth if r['case'].startswith(f'depth{d}-{n}-{k}-')])])
depth3=read(O/'speculation/depth3/results.json',[])
table(['Deployment max depth','Input','Task','Trials','Decode median','Acceptance median'],[[3,n,k,len(rs),fmt(med([r['decode_tps'] for r in rs if r.get('decode_tps')])),fmt(med([r['acceptance'] for r in rs if r.get('acceptance') is not None]),3)] for n in [256,2000] for k in ['prose','code'] if (rs:=[r for r in depth3 if r['case'].startswith(f'deployment3-{n}-{k}-')])])
add('Seed 20261202 is used only for these diagnostics, with temperature/top-p/top-k left to the repository. Exact comparisons include reasoning, final text, completion count and finish reason. Same-seed outputs can differ between verification shapes due to numerical differences; any divergence is reported, and no losslessness claim follows from stochastic throughput or successful functional tasks. No greedy or new llama.cpp reference gate is claimed.')
table(['Same-configuration repeat','Case','Identical'],[[r['mode'],r['case'],r['identical']] for r in repeat])
table(['Drafted vs undrafted case','Identical','Drafted output','Undrafted output','Acceptance'],[[r['case'],r['identical'],r['drafted_tokens'],r['undrafted_tokens'],fmt(r['acceptance'],3)] for r in equiv])
for r in equiv:
 if not r['identical']:add(f"Divergence `{r['case']}` at concatenated reasoning/final character {r['first_difference_character']}: drafted `{r['drafted_fragment']!r}`; undrafted `{r['undrafted_fragment']!r}`. This requires follow-up before claiming exact speculative equivalence; its cause is not established by this comparison alone.")
cancel=read(O/'speculation/on/cancellation.json',{})
if cancel:
 statuses=cancel.get('status',[]);last=statuses[-1]['data'][0]['loom']['status'] if statuses else {}
 add('Cancellation: disconnect after '+str(len(cancel.get('events',[])))+' streamed events; final observed active requests '+str(last.get('active_requests'))+'. The following ordinary request and full streamed evidence are saved.')
add('### Focused long-prefix replay follow-up')
add('Identical saved 49,152/64k code requests are replayed twice sequentially on each deployment. Cached counts are observed, not forced; the drafted follow-up follows the large sweep, which can evict old prefixes. Exact comparisons include reasoning, final text, native completion count and finish. This checks single-stream reproducibility with and without observed prefix reuse.')
for mode in ['on','off']:
 rs=read(O/'speculation'/mode/'long-reuse/results.json',[])
 table(['Speculation','Replay','Input','Cached','Output','Same as original','Same as previous replay','First different character'],[[mode,r['case'],r.get('prompt_tokens'),r.get('cached_tokens'),r.get('completion_tokens'),r['identical_to_original'],r['identical_to_previous'],r['first_difference_character']] for r in rs])
add('## Maximum decode across varied code and math')
add('Twelve discovery prompts: Python LRU/TTL cache, expression parser, graph algorithms, JSON-lines processing, Rust generational arena, PostgreSQL transactions; and number theory, eigendecomposition, probability, calculus, combinatorics and least squares. All keep default high thinking, automatic speculation and the recommended sampler. Discovery uses a 2,048-token budget; eligibility requires at least 512 native output tokens and no cached input. Reported decode covers the full generation after the first token, not a short burst. Output includes reasoning, which is separated in raw responses. This is a search over workloads, not a hardware ceiling or proof of solution correctness.')
maxrows=read(O/'max-decode/results.json',[]);maxsummary=read(O/'max-decode/summary.json',[])
add('The two fastest eligible discovery tasks per category receive two fresh repetitions with an 8,192-token budget. Longer outputs can reach visible answers and change the mixture of reasoning/final tokens. Confirmation medians exclude discovery, reducing selection bias; two confirmation samples remain a limited repeatability check.')
table(['Task','Category','Discovery tok/s','Fresh confirmation tok/s','Confirmation median','Best single run'],[[r['case'],r['kind'],fmt(r['discovery']),', '.join(fmt(x) for x in r['confirmation_samples']),fmt(r['confirmation_median']),fmt(r['best'])] for r in maxsummary])
table(['Sample','Phase','Input','Output','Reasoning chars','Visible chars','Prefill tok/s','TTFT seconds','Decode tok/s','Acceptance','Finish','Eligible'],[[r['case'],r['phase'],r.get('prompt_tokens'),r.get('completion_tokens'),r.get('reasoning_chars'),r.get('visible_chars'),fmt(r.get('prefill_tps'),1),fmt(r.get('ttft_s'),3),fmt(r.get('decode_tps')),fmt(r.get('acceptance'),3),r.get('finish'),r.get('eligible')] for r in maxrows])
add('### Separate low-effort diagnostic')
add('Four selected code/math prompts explicitly request reasoning_effort=low, while retaining the recommended sampler and automatic speculative decoding. They use an 8,192-token budget; the fastest discovery case per category receives two fresh repetitions. This changes reasoning effort, so compare these only with the effort label shown. An effort hint does not guarantee no reasoning. Completion, visible-text counts and truncations remain explicit; no code or math correctness claim follows from rate alone.')
low=read(O/'max-decode-low-effort/results.json',[]);lowsummary=read(O/'max-decode-low-effort/summary.json',[])
table(['Low-effort task','Discovery','Fresh confirmations','Confirmation median','Best single run'],[[r['case'],fmt(r['discovery']),', '.join(fmt(x) for x in r['confirmation_samples']),fmt(r['confirmation_median']),fmt(r['best'])] for r in lowsummary])
table(['Sample','Phase','Input','Output','Reasoning chars','Visible chars','Prefill','TTFT seconds','Decode','Acceptance','Finish'],[[r['case'],r['phase'],r.get('prompt_tokens'),r.get('completion_tokens'),r.get('reasoning_chars'),r.get('visible_chars'),fmt(r.get('prefill_tps'),1),fmt(r.get('ttft_s'),3),fmt(r.get('decode_tps')),fmt(r.get('acceptance'),3),r.get('finish')] for r in low])
add('## Completed realistic answers')
add('Nine historical support/code/release requests at 256, 1k and 2k input, byte-identical to earlier tasks; up to 1,024 output tokens, one sampled response per case. Independent JSON/content/code graders are retained. Truncation is reported separately from incorrect completed code.')
table(['Task','Prefill','Decode','Output','Finish','Grade'],[[r['case_id'],fmt(r.get('prefill_tps'),1),fmt(r.get('decode_tps')),r.get('completion_tokens'),r.get('finish'),r.get('grade')] for r in real])
retries=read(O/'speculation/on/quality-budget-retries.json',[])
add('Retry results do not erase the original 1,024-token-budget outcomes. They are new unseeded trajectories; a passing retry that finishes below 1,024 tokens also reflects sampling variability, rather than proving that budget alone caused the initial failure.')
table(['Truncated case retry','Budget','Output','Finish','Grade'],[[r['case'],r['budget'],r.get('completion_tokens'),r.get('finish'),r['grade']] for r in retries])
add('## Tool loops and Pi agent session')
for mode in ['on','off']:
 a=read(O/f'agent-{mode}.json',{});turns=a.get('turns',[])
 add(f'Thinking {mode}: {len(turns)} turns, '+str(sum(not all(t.get(k,False) for k in ['render_ok','reuse_ok','calls_ok']) for t in turns))+' structural/render/reuse failures. Thinking off is a template effort hint; it does not guarantee no reasoning.')
add('Pi runs the same calibrated delivery-engine project fixture as December 1: repair core modules, then implement a CLI in the same conversation. Compaction is disabled, tests/policies/fixtures are protected, independent tests remain outside the workspace, and max_tokens=200000−native input for every request. A sustained-loop watchdog records evidence and stops repetitive thinking without tool progress. One sampled session is not a general reliability estimate.')
table(['Stage','Seconds','Visible passed/total','Independent passed/total','Peak input','Requests','Protected changes','Passed'],[[r['phase'],fmt(r['seconds']),f"{r['evaluation']['visible']['passed']}/{r['evaluation']['visible']['total']}",f"{r['evaluation']['independent']['passed']}/{r['evaluation']['independent']['total']}",r.get('peak_input_tokens'),r.get('model_requests'),len(r['evaluation']['immutable_changes']),r['evaluation']['passed']] for r in pi.get('phases',[])])
if pi:
 add(f"Pi passed: **{pi.get('passed')}**; combined stage time {sum(r['seconds'] for r in pi.get('phases',[])):.2f}s; largest response {max((u.get('output',0) for r in pi.get('phases',[]) for u in r.get('usage',[])),default=0):,} native tokens.")
for p in sorted(PI.glob('*loop-stop.json')):add('Watchdog stop: '+p.read_text())
add('## Concurrent throughput')
table(['Deployment','Aggregate four-stream tok/s','Trials','Acceptance median'],[[k,fmt(med([r['agg_tps'] for r in c4(k)])),', '.join(fmt(r['agg_tps']) for r in c4(k)),fmt(med([r['acceptance'] for r in c4(k) if r.get('acceptance') is not None]),3)] for k in ['drafted','undrafted']])
add('Four-stream values are aggregate steady-state throughput, not single-stream decode. Warmup passes and native/SSE counts are saved. The default speculative deployment can adapt its depth under concurrency. The undrafted deployment explicitly disables speculation.')
add('Mixed-context batching is excluded from this report and the upload package at the user’s request. Four-stream results above use the uniform steady-state workload.')
add('## Every exact-context measurement')
for name,rs in groups.items():
 add('### '+name)
 table(['Case','Input','Output','Reasoning chars','Visible chars','Prefill','Decode','Acceptance','Finish','Valid'],[[r['case_id'],r.get('prompt_tokens'),r.get('completion_tokens'),r.get('reasoning_chars'),r.get('visible_chars'),fmt(r.get('prefill_tps'),1),fmt(r.get('decode_tps')),fmt(r.get('acceptance'),3),r.get('finish'),r.get('valid')] for r in rs])
add('## Validation, limits and raw evidence')
add('Measurement-protocol validation: **'+str(validation['passed'])+'**. '+json.dumps({k:v for k,v in validation.items() if k!='cases'})+'. This is separate from functional grades, exact speculative equivalence, and report conclusions.')
if (O/'failures.txt').exists():add('Recorded failures:\n\n'+(O/'failures.txt').read_text())
add('Long endpoint measurements have one trial per task/configuration; three-trial measurements also retain sampling and thermal noise. Acceptance varies with generated content. These local measurements are not a reproduction of another machine’s published card. No power or kernel tuning was performed.')
for p in sorted(O.iterdir()):
 if p.name not in ['report.md'] and not p.name.startswith('mixed'):add('- ['+str(p.relative_to(R))+']('+str(p.relative_to(R))+')')
for p in [PI/'result.json',PI/'session.html',PI/'provider-requests.jsonl',PI/'request-limits.jsonl',PI/'phase-1-patch.diff',PI/'phase-2-patch.diff',PI.parent/'manifest.json',R/'models/inkling-91ce55f0-200k/model.json',OLD/'perf.jsonl',OLD/'current/results.json',R/'scripts/run-inkling-dec2.sh',R/'scripts/inkling-dec2-spec.py']:
 if p.exists():add('- ['+str(p.relative_to(R))+']('+str(p.relative_to(R))+')')
add('Regenerate without inference: `runtime/.tools/bin/python scripts/report-inkling-dec2.py`.')
report='\n'.join(L);(O/'report.md').write_text(report)
if validation['complete']:(R/'inkling-latest-dev.md').write_text(report)
(O/'summary.json').write_text(json.dumps(dict(revision=rev,validation_passed=validation['passed'],aggregates=aggs,standard=perf,c4={k:c4(k) for k in ['drafted','undrafted']},max_decode=maxsummary,max_decode_low_effort=lowsummary,speculative_equivalence=equiv,repeatability=repeat,pi=pi),indent=2)+'\n')
print(json.dumps({k:v for k,v in validation.items() if k!='cases'},indent=2))
