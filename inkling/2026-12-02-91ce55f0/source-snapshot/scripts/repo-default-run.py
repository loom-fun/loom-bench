"""Run an existing HTTP benchmark while deferring sampling to the served model card.
Removes helper-injected greedy/penalty/seed controls at the requests boundary,
records the transmitted sampler keys, and leaves prompts and inference limits intact.
"""
import hashlib,json,os,runpy,sys,threading,time
from pathlib import Path
import requests
CONTROLS={'temperature','top_p','top_k','min_p','seed','repeat_penalty','repetition_penalty','presence_penalty','frequency_penalty','typical_p','tfs_z','logit_bias','mirostat','mirostat_tau','mirostat_eta'}
original=requests.sessions.Session.request;lock=threading.Lock()
def request(self,method,url,*args,**kwargs):
 if str(method).upper()=='POST' and '/v1/chat/completions' in str(url):
  body=kwargs.get('json');encoded=False
  if body is None and isinstance(kwargs.get('data'),(str,bytes)):
   try:body=json.loads(kwargs['data']);encoded=True
   except (ValueError,UnicodeError):pass
  if isinstance(body,dict):
   removed={k:v for k,v in body.items() if k in CONTROLS};body={k:v for k,v in body.items() if k not in CONTROLS};
   if encoded:kwargs['data']=json.dumps(body)
   else:kwargs['json']=body
   assert not CONTROLS.intersection(body)
   audit=os.environ.get('LOOM_SAMPLING_AUDIT')
   if audit:
    row=dict(time=time.time(),url=str(url),sampling_mode='repository-default',transmitted_sampler_keys=sorted(CONTROLS.intersection(body)),removed_helper_overrides=removed,request_sha256=hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest(),max_tokens=body.get('max_tokens'))
    with lock,open(audit,'a') as f:f.write(json.dumps(row)+'\n')
 return original(self,method,url,*args,**kwargs)
requests.sessions.Session.request=request
script=Path(sys.argv[1]).resolve();sys.argv=sys.argv[1:];sys.path.insert(0,str(script.parent));runpy.run_path(str(script),run_name='__main__')
