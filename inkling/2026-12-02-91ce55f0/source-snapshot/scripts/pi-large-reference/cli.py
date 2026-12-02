import argparse,json,sys
from pathlib import Path
from .config import load_policy
from .engine import process
from .store import ReceiptStore
ACTIONS=['ack','retry','dead_letter','duplicate','invalid']
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--policies',required=True);ap.add_argument('--now-ms',required=True,type=int);ap.add_argument('--summary');a=ap.parse_args()
    store=ReceiptStore();counts={k:0 for k in ACTIONS};tenants={}
    for line,text in enumerate(sys.stdin,1):
        if not text.strip():continue
        try:
            event=json.loads(text)
            if not isinstance(event,dict) or not all(k in event for k in ['tenant','id','status','method','attempt']):raise ValueError('event')
            policy=load_policy(a.policies,event['tenant']);r=process(event,policy,store,a.now_ms);r.update(line=line,owner=policy['audit']['owner'])
            row=tenants.setdefault(event['tenant'],{k:0 for k in ACTIONS});row[r['action']]+=1
        except (ValueError,KeyError,TypeError,AttributeError):r=dict(action='invalid',line=line,reason='invalid_record')
        counts[r['action']]+=1;print(json.dumps(r))
    if a.summary:Path(a.summary).write_text(json.dumps(dict(actions=counts,tenants=tenants)))
if __name__=='__main__':main()
