import copy,json,math,unittest
from pathlib import Path
from datetime import datetime,timezone
from delivery.config import load_policy
from delivery.retry import parse_retry_after,backoff_ms,eligible
from delivery.store import ReceiptStore
from delivery.engine import process
ROOT=Path(__file__).resolve().parents[1]
POLICY=json.loads((ROOT/'policies/defaults.json').read_text())
NOW=1795348800000
DT=datetime.fromtimestamp(NOW/1000,timezone.utc)
def event(**kw):
    x=dict(tenant='tenant-0000',id='delivery-1',status=503,method='GET',attempt=0);x.update(kw);return x
class PolicyTests(unittest.TestCase):
    def test_nested_defaults(self):
        p=load_policy(ROOT/'policies','tenant-0000');self.assertIn('cap_ms',p['retry']);self.assertIn('safe_methods',p['retry'])
    def test_all_tenants_load(self):
        for f in sorted((ROOT/'policies/tenants').glob('*.json')):
            raw=json.loads(f.read_text());p=load_policy(ROOT/'policies',f.stem)
            self.assertEqual(p['retry']['base_ms'],raw['retry']['base_ms'])
            self.assertEqual(p['routing']['retry_queue'],raw['routing']['retry_queue'])
            self.assertIn('keyed_methods',p['retry']);self.assertIn('dead_letter_queue',p['routing'])
    def test_returned_objects_independent(self):
        p=load_policy(ROOT/'policies','tenant-0000');before=copy.deepcopy(p);load_policy(ROOT/'policies','tenant-0001');self.assertEqual(p,before)
    def test_return_mutation_not_cached(self):
        p=load_policy(ROOT/'policies','tenant-0000');p['retry']['cap_ms']=-9
        self.assertGreater(load_policy(ROOT/'policies','tenant-0000')['retry']['cap_ms'],0)
    def test_missing(self):
        with self.assertRaises(KeyError):load_policy(ROOT/'policies','missing-tenant')
class RetryTests(unittest.TestCase):
    def test_numeric_ms(self):self.assertEqual(parse_retry_after('1.25'),1250)
    def test_fractional_rounding(self):self.assertEqual(parse_retry_after('0.0011'),2)
    def test_negative(self):self.assertEqual(parse_retry_after('-5'),0)
    def test_nonfinite(self):
        for v in ['NaN','inf','-inf']:self.assertIsNone(parse_retry_after(v))
    def test_invalid(self):self.assertIsNone(parse_retry_after('invalid header'))
    def test_missing(self):self.assertIsNone(parse_retry_after(None))
    def test_http_date(self):self.assertEqual(parse_retry_after('Sun, 22 Nov 2026 12:00:05 GMT',DT),5000)
    def test_exponential(self):self.assertEqual(backoff_ms(3,250,10000),2000)
    def test_zero(self):self.assertEqual(backoff_ms(0,250,10000),250)
    def test_server_minimum(self):self.assertEqual(backoff_ms(3,250,10000,'0.1'),2000)
    def test_server_exceeds_cap(self):self.assertEqual(backoff_ms(0,250,2000,'20'),20000)
    def test_validation(self):
        for args in [(-1,250,2000),(1.5,250,2000),(True,250,2000),(0,0,2000),(0,250,0),(0,float('inf'),2000)]:
            with self.subTest(args=args),self.assertRaises(ValueError):backoff_ms(*args)
    def test_eligibility(self):
        self.assertTrue(eligible(503,'get',None,POLICY));self.assertFalse(eligible(501,'GET',None,POLICY));self.assertFalse(eligible(503,'POST',None,POLICY));self.assertTrue(eligible(503,'POST','key',POLICY))
    def test_policy_override(self):
        p=copy.deepcopy(POLICY);p['retry']['statuses']=[429];p['retry']['safe_methods']=['HEAD'];p['retry']['keyed_methods']=[]
        self.assertFalse(eligible(503,'HEAD',None,p));self.assertFalse(eligible(429,'GET',None,p));self.assertTrue(eligible(429,'HEAD',None,p))
class StoreTests(unittest.TestCase):
    def test_tenant_scope(self):
        s=ReceiptStore();s.mark('a','id',1000,500);self.assertTrue(s.seen('a','id',1001));self.assertFalse(s.seen('b','id',1001))
    def test_expiration(self):
        s=ReceiptStore();s.mark('a','id',1000,500);self.assertTrue(s.seen('a','id',1499));self.assertFalse(s.seen('a','id',1500))
    def test_invalid_ttl(self):
        with self.assertRaises(ValueError):ReceiptStore().mark('a','id',0,0)
class EngineTests(unittest.TestCase):
    def test_retry(self):
        s=ReceiptStore();r=process(event(),POLICY,s,NOW);self.assertEqual(r,dict(tenant='tenant-0000',id='delivery-1',action='retry',reason='transient',delay_ms=250,due_ms=NOW+250,queue='retry-default'));self.assertFalse(s.seen('tenant-0000','delivery-1',NOW))
    def test_exhaustion(self):
        p=copy.deepcopy(POLICY);p['retry']['max_attempts']=3;r=process(event(attempt=2),p,ReceiptStore(),NOW);self.assertEqual(r['reason'],'attempts_exhausted');self.assertIsNone(r['due_ms'])
    def test_nonretryable(self):
        r=process(event(status=400),POLICY,ReceiptStore(),NOW);self.assertEqual(r['action'],'dead_letter');self.assertEqual(r['reason'],'not_retryable');self.assertIsNone(r['due_ms'])
    def test_post_not_idempotent(self):self.assertEqual(process(event(method='POST'),POLICY,ReceiptStore(),NOW)['action'],'dead_letter')
    def test_header_date(self):self.assertEqual(process(event(retry_after='Sun, 22 Nov 2026 12:00:05 GMT'),POLICY,ReceiptStore(),NOW)['delay_ms'],5000)
    def test_ack_then_duplicate(self):
        s=ReceiptStore();a=process(event(status=204),POLICY,s,NOW);b=process(event(status=204),POLICY,s,NOW+1);self.assertEqual(a['action'],'ack');self.assertIsNone(a['queue']);self.assertIsNone(a['due_ms']);self.assertEqual(b['action'],'duplicate');self.assertIsNone(b['due_ms'])
    def test_invalid_attempt(self):
        with self.assertRaises(ValueError):process(event(attempt=-1),POLICY,ReceiptStore(),NOW)
    def test_queues(self):
        p=copy.deepcopy(POLICY);p['routing'].update(retry_queue='retry-special',dead_letter_queue='dlq-special');self.assertEqual(process(event(),p,ReceiptStore(),NOW)['queue'],'retry-special');self.assertEqual(process(event(status=400),p,ReceiptStore(),NOW)['queue'],'dlq-special')
