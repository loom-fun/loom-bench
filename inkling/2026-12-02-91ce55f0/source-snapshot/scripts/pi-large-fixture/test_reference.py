"""Independent behavioral checks against the published fixture contract."""
import copy,json,unittest,math
from pathlib import Path
from datetime import datetime,timezone
from email.utils import parsedate_to_datetime
from delivery.config import load_policy
from delivery.retry import parse_retry_after,backoff_ms,eligible
from delivery.store import ReceiptStore
from delivery.engine import process
ROOT=Path(__file__).resolve().parents[1] if (Path(__file__).resolve().parents[1]/'policies').exists() else Path(__import__('os').environ['PROJECT_ROOT'])
NOW=1795348800000

def merge(a,b):
    out=copy.deepcopy(a)
    for k,v in b.items():out[k]=merge(out[k],v) if isinstance(v,dict) and isinstance(out.get(k),dict) else copy.deepcopy(v)
    return out

def expected_policy(tenant):return merge(json.loads((ROOT/'policies/defaults.json').read_text()),json.loads((ROOT/'policies/tenants'/(tenant+'.json')).read_text()))

def expected(event,p,seen=False):
    t=event['tenant'];id=event['id'];status=event['status'];a=event.get('attempt',0);method=event.get('method','GET').upper();r=p['retry']
    action='dead_letter';reason='not_retryable';delay=0;due=None;queue=p['routing']['dead_letter_queue']
    if seen:action='duplicate';reason='duplicate';queue=None
    elif 200<=status<300:action='ack';reason='delivered';queue=None
    elif status in r['statuses'] and (method in r['safe_methods'] or (method in r['keyed_methods'] and bool(event.get('idempotency_key')))):
        if a+1>=r['max_attempts']:reason='attempts_exhausted'
        else:
            action='retry';reason='transient';delay=min(r['cap_ms'],r['base_ms']*2**a);queue=p['routing']['retry_queue']
            value=event.get('retry_after')
            if value is not None:
                try:
                    seconds=float(value)
                    if math.isfinite(seconds):delay=max(delay,math.ceil(max(0,seconds)*1000))
                except (ValueError,TypeError):
                    try:delay=max(delay,math.ceil(max(0,(parsedate_to_datetime(value)-datetime.fromtimestamp(NOW/1000,timezone.utc)).total_seconds())*1000))
                    except (ValueError,TypeError,OverflowError):pass
            due=NOW+delay
    return dict(tenant=t,id=id,action=action,reason=reason,delay_ms=delay,due_ms=due,queue=queue)

class IndependentPolicyTests(unittest.TestCase):
    def test_every_policy_matches_recursive_merge(self):
        for f in sorted((ROOT/'policies/tenants').glob('*.json')):self.assertEqual(load_policy(ROOT/'policies',f.stem),expected_policy(f.stem),f.stem)
    def test_defaults_not_cross_contaminated(self):
        fs=sorted((ROOT/'policies/tenants').glob('*.json'))
        snapshots=[(f.stem,copy.deepcopy(load_policy(ROOT/'policies',f.stem))) for f in fs]
        for t,p in snapshots:self.assertEqual(p,expected_policy(t),t)
    def test_nonfinite_and_submillisecond(self):
        for value,want in [('nan',None),('Infinity',None),('-Infinity',None),('0.00001',1),('-0.00001',0),('2.0011',2002)]:self.assertEqual(parse_retry_after(value),want)
    def test_attempt_string_rejected(self):
        with self.assertRaises(ValueError):backoff_ms('2',100,1000)
    def test_float_base(self):self.assertEqual(backoff_ms(2,0.5,10),2)
    def test_past_date(self):self.assertEqual(parse_retry_after('Sun, 22 Nov 2026 11:59:59 GMT',datetime.fromtimestamp(NOW/1000,timezone.utc)),0)
class IndependentEngineTests(unittest.TestCase):
    def test_policy_driven_matrix(self):
        for f in sorted((ROOT/'policies/tenants').glob('*.json')):
            p=expected_policy(f.stem)
            for i,(status,method,key,attempt,header) in enumerate([(503,'GET',None,0,None),(429,'POST','key',1,'1.25'),(501,'GET',None,0,None),(204,'POST',None,0,None),(504,'HEAD',None,p['retry']['max_attempts']-1,None),(429,'PATCH',None,0,'NaN')]):
                e=dict(tenant=f.stem,id='matrix-'+str(i),status=status,method=method,attempt=attempt,idempotency_key=key,retry_after=header)
                self.assertEqual(process(e,p,ReceiptStore(),NOW),expected(e,p),str((f.stem,i)))
    def test_retry_is_not_a_receipt(self):
        t='tenant-0000';p=expected_policy(t);p['retry'].update(statuses=[503],safe_methods=['GET'],max_attempts=5)
        s=ReceiptStore();e=dict(tenant=t,id='same',status=503,method='GET',attempt=0)
        process(e,p,s,NOW);e['attempt']=1;self.assertEqual(process(e,p,s,NOW+1)['action'],'retry')
    def test_receipt_cross_tenant_and_ttl(self):
        s=ReceiptStore();s.mark('a','same',1000,750);self.assertTrue(s.seen('a','same',1749));self.assertFalse(s.seen('a','same',1750));self.assertFalse(s.seen('b','same',1001))
    def test_invalid_attempt_before_mark(self):
        p=expected_policy('tenant-0000');s=ReceiptStore()
        for v in [True,-1,2.0,'2']:
            with self.assertRaises(ValueError):process(dict(tenant='tenant-0000',id='invalid',status=200,method='GET',attempt=v),p,s,NOW)
        self.assertFalse(s.seen('tenant-0000','invalid',NOW))
