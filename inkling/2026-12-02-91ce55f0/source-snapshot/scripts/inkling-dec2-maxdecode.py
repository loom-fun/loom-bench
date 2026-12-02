"""Diverse code/math decode search; package defaults, then held-out repetitions."""
import importlib.util,json,os,re,statistics,sys,time
from pathlib import Path
import requests
R=Path(__file__).resolve().parents[1];O=Path(os.environ['INKLING_OUT']);EFFORT=os.environ.get('INKLING_MAX_EFFORT');D=O/('max-decode-low-effort' if EFFORT else 'max-decode');D.mkdir(exist_ok=True)
s=importlib.util.spec_from_file_location('pc',R/'scripts/inkling-refresh-prose-code.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
TASKS={
 'code-lru':('code','Implement a production-quality Python LRU cache with TTL, a monotonic injected clock, thread safety, capacity eviction, statistics, and comprehensive unittest tests. Include the complete module and tests, with detailed type annotations and docstrings. Use only the standard library.'),
 'code-parser':('code','Implement a complete recursive-descent arithmetic parser in Python, with lexer source positions, unary operators, precedence, right-associative exponentiation, parentheses, named variables, clear error diagnostics, and extensive unittest tests. Provide the full implementation, not a sketch.'),
 'code-graph':('code','Write a complete Python graph algorithms module with typed adjacency lists, BFS, DFS, topological sort with cycle reporting, Dijkstra with path reconstruction, and comprehensive deterministic unittest tests for edge cases. Include complete code and docstrings.'),
 'code-json':('code','Implement a fully typed Python JSON-lines processing library with incremental UTF-8 decoding, line numbers, configurable malformed-record handling, bounded batches, transformations, context managers and extensive unittest tests. Give the entire working implementation using only the standard library.'),
 'code-rust':('code','Implement a Rust library for a generic arena with generational handles, checked insert/get/get_mut/remove, reuse of vacant slots, iterators and comprehensive unit tests. Discuss invariants in code comments and provide the complete implementation without external crates.'),
 'code-sql':('code','Design a PostgreSQL schema and SQL queries for a multi-tenant order and inventory system. Include constraints, indexes, idempotent order submission, inventory reservation transactions, cancellation, reporting queries and detailed migration SQL. Develop all SQL fully and explain concurrency choices.'),
 'math-number':('math','Develop a detailed self-contained derivation of the Chinese remainder theorem for pairwise coprime moduli, prove uniqueness, give the constructive algorithm and its correctness, then solve x=2 mod 3, x=3 mod 5, x=2 mod 7, checking every congruence. Explain how the generalized case differs.'),
 'math-linear':('math','Work through the spectral decomposition of the matrix [[2,1,0],[1,2,0],[0,0,3]] in full detail. Derive the characteristic polynomial, eigenvalues, orthonormal eigenvectors, projectors, powers and matrix exponential. Prove and explicitly verify each identity, and discuss the repeated eigenspace.'),
 'math-probability':('math','Derive the mean, variance and moment generating function of a binomial random variable from first principles in several independent ways. Then derive the Poisson limit with rigorous limiting steps and explain when the approximation is accurate. Include fully worked numerical examples.'),
 'math-calculus':('math','Give a detailed derivation of the Taylor series of log(1+x), including its radius of convergence, behavior at each endpoint, remainder bounds and termwise integration justification. Use it to approximate log(2), and provide rigorous error estimates and convergence acceleration.'),
 'math-combinatorics':('math','Prove the Catalan-number formula by both the reflection principle and generating functions. Derive the recurrence, solve the quadratic generating-function equation, extract coefficients step by step, and compute C_0 through C_10 with checks. Explain the bijections to binary trees and balanced parentheses.'),
 'math-optimization':('math','Derive ordinary least squares and ridge regression from first principles, including normal equations, the rank-deficient case, singular-value decomposition, uniqueness, bias and variance, and the influence of the regularization parameter. Work through a concrete small matrix example with explicit arithmetic.')}
if EFFORT:
 TASKS={k:v for k,v in TASKS.items() if k in ['code-parser','code-json','math-combinatorics','math-calculus']}
rows=[]
def run(case,trial,phase):
 budget=8192 if EFFORT or phase!='discovery' else 2048
 kind,prompt=TASKS[case]
 body=dict(model='Inkling-2-Mini',messages=[dict(role='system',content=f'[maxdecode-{case}-{trial}-{phase}] Complete the requested task carefully and in detail.'),dict(role='user',content=prompt)],max_tokens=budget,stream=True,stream_options=dict(include_usage=True))
 assert not {'temperature','top_p','top_k','min_p','seed','draft_depth'}.intersection(body)
 if EFFORT:body['reasoning_effort']=EFFORT
 name=f'{case}-{phase}-{trial}';m.save(D/(name+'.request.json'),body)
 native=requests.post(m.URL+'/v1/chat/completions/input_tokens',json={k:body[k] for k in ['model','messages']},timeout=60);native.raise_for_status();native=native.json()['input_tokens']
 before=m.server_draft_counters(m.URL);print('START',name,flush=True)
 r=m.infer(body,D/(name+'.sse.jsonl'));after=m.server_draft_counters(m.URL)
 r.update(case=case,kind=kind,trial=trial,phase=phase,budget=budget,reasoning_effort=EFFORT or 'template-default',acceptance=m.acceptance_between(before,after),counters_before=before,counters_after=after,request_sha256=m.digest(body),reasoning_chars=len(r.get('reasoning','')),visible_chars=len(r.get('text','')))
 r['eligible']=r.get('status')==200 and not r.get('error') and r.get('completion_tokens',0)>=512 and r.get('prompt_tokens')==native and r.get('cached_tokens')==0
 m.save(D/(name+'.json'),r);rows.append(r);m.save(D/'results.json',rows)
 print(json.dumps({k:v for k,v in r.items() if k not in ['text','reasoning','usage','counters_before','counters_after']}),flush=True)
 if r.get('status')!=200 or r.get('error'):raise RuntimeError('Maximum-decode sample failed')
 return r
for case in TASKS:run(case,1,'discovery')
selected=[]
for kind in ['code','math']:
 candidates=sorted([r for r in rows if r['kind']==kind and r['eligible']],key=lambda r:r['decode_tps'],reverse=True)[:1 if EFFORT else 2]
 selected.extend(r['case'] for r in candidates)
m.save(D/'selection.json',dict(selected=selected,criterion=('Top eligible discovery case in each category, all 8192 budget, low effort; two fresh confirmation repetitions.' if EFFORT else 'Top two eligible discovery cases in each category (2048 budget); two fresh repetitions per selected case with 8192 budget. Different output budgets can expose different reasoning/final phases.')+' Repetition medians exclude discovery to reduce winner-selection bias.',minimum_output=512))
for trial in [1,2]:
 for case in selected:run(case,trial,'confirmation')
summary=[]
for case in TASKS:
 rs=[r for r in rows if r['case']==case and r['eligible']]
 holdout=[r['decode_tps'] for r in rs if r['phase']=='confirmation']
 summary.append(dict(case=case,kind=TASKS[case][0],eligible=len(rs),discovery=next((r['decode_tps'] for r in rs if r['phase']=='discovery'),None),confirmation_median=statistics.median(holdout) if holdout else None,confirmation_samples=holdout,best=max([r['decode_tps'] for r in rs],default=None)))
m.save(D/'summary.json',summary)
