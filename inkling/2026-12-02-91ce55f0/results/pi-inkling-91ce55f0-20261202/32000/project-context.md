<repository-file path="README.md">
# DispatchDesk delivery engine

A dependency-free Python service simulates tenant-scoped delivery decisions. This benchmark repository is a controlled maintenance fixture, not a production deployment. No network or third-party packages are needed.

## Change request 01: repair the core

Several regressions span configuration loading, retry parsing, eligibility, deduplication and engine decisions. Preserve the public signatures in `delivery/`. Implement the contract below and run `python3 -m unittest discover -s tests -v`. Do not change tests, policies, fixtures, or documentation.

### Configuration

`load_policy(root, tenant)` reads `root/defaults.json` and `root/tenants/<tenant>.json`. Merge objects recursively; tenant leaves replace default leaves. Lists replace lists completely. Preserve unknown fields and never mutate a previously returned policy or cached defaults. Missing tenants raise KeyError. The effective retry fields, routing queues, audit owner and receipt TTL are consumed by the engine and later batch interface. Every tenant file is a real input to the fixture tests. Operational metadata distinguishes regional queues, owners, and delivery contracts; it must remain intact.

### Retry behavior

`parse_retry_after(value, now=None)` returns integer milliseconds or None for missing/invalid input. Numeric seconds may be fractional. Positive fractional milliseconds round up; negative seconds clamp to zero. NaN and infinity are invalid. Accept RFC HTTP-date strings and subtract the supplied timezone-aware datetime (current UTC if omitted); past dates clamp to zero.

`backoff_ms(attempt, base_ms, cap_ms, retry_after=None, now=None)` uses zero-based exponential backoff: min(cap_ms, base_ms * 2**attempt). Attempt must be a nonnegative integer (bool is invalid); base and cap must be positive finite numbers. Invalid parameters raise ValueError. A valid server delay is a minimum and can exceed the client cap. A missing/invalid header leaves client backoff unchanged.

`eligible(status, method, idempotency_key, policy)` requires status in policy.retry.statuses and either an uppercased method in policy.retry.safe_methods or a method in policy.retry.keyed_methods with a nonempty idempotency key. Respect tenant overrides; do not hard-code generic HTTP retry behavior.

### Receipt store

`ReceiptStore.seen(tenant, event_id, now_ms)` is tenant-scoped. A receipt is live strictly before its expiration, not at the expiration timestamp. `mark(tenant, event_id, now_ms, ttl_ms)` stores a millisecond TTL and rejects nonpositive TTL with ValueError. Mark only successfully delivered events. A scheduled retry or dead letter must never suppress a future attempt. Identical event IDs in different tenants are independent.

### Decision engine

`process(event, policy, store, now_ms)` takes a dict with tenant, id, status, method and attempt. Optional fields are retry_after and idempotency_key. A bool/non-integer/negative attempt raises ValueError before side effects. The `now_ms` argument is Unix epoch milliseconds; forward its UTC datetime equivalent to HTTP-date parsing.

Return exactly these fields: tenant, id, action, reason, delay_ms, due_ms, queue.

- A live prior receipt: action duplicate, reason duplicate, delay_ms 0, due_ms None, queue None.
- Status 200–299: action ack, reason delivered, delay_ms 0, due_ms None, queue None; mark the receipt with policy.dedupe_ttl_ms.
- Ineligible status/method: action dead_letter, reason not_retryable, delay_ms 0, due_ms None, queue policy.routing.dead_letter_queue.
- Eligible but attempt+1 >= policy.retry.max_attempts: action dead_letter, reason attempts_exhausted, zero delay, due_ms None, dead-letter queue. max_attempts includes the current first attempt numbered zero.
- Otherwise: action retry, reason transient, delay computed by backoff_ms, due_ms now_ms+delay, queue policy.routing.retry_queue. Do not mark a receipt.

Read operational policy inputs as data. Existing policies, fixture records and tests are immutable. A later change request will exercise the repaired library through a batch auditing CLI.

</repository-file>

<repository-file path="delivery/__init__.py">

</repository-file>

<repository-file path="delivery/cli.py">
"""Batch auditing interface. Implemented in change request 02."""
def main():
    raise NotImplementedError('The batch audit interface is not implemented')
if __name__=='__main__':main()

</repository-file>

<repository-file path="delivery/config.py">
"""Tenant policy loading."""
import json
from pathlib import Path
_CACHE = {}
def load_policy(root, tenant):
    root=Path(root)
    if str(root) not in _CACHE:
        _CACHE[str(root)] = json.loads((root/'defaults.json').read_text())
    policy = _CACHE[str(root)]
    tenant_file=root/'tenants'/(tenant+'.json')
    if not tenant_file.exists(): raise KeyError(tenant)
    policy.update(json.loads(tenant_file.read_text()))
    return policy

</repository-file>

<repository-file path="delivery/engine.py">
"""Apply tenant policies to delivery results."""
from datetime import datetime,timezone
from .retry import eligible,backoff_ms

def process(event,policy,store,now_ms):
    tenant=event['tenant'];event_id=event['id'];attempt=event.get('attempt',0)
    def result(action,reason,delay=0):
        queue=policy['routing']['retry_queue'] if action=='retry' else policy['routing']['dead_letter_queue']
        return dict(tenant=tenant,id=event_id,action=action,reason=reason,delay_ms=delay,due_ms=now_ms+delay,queue=queue)
    if store.seen(tenant,event_id,now_ms): return result('duplicate','duplicate')
    status=event['status'];method=event.get('method','GET')
    if 200 <= status < 300:
        store.mark(tenant,event_id,now_ms,policy['dedupe_ttl_ms'])
        return result('ack','delivered')
    retry=policy['retry']
    if eligible(status,method,event.get('idempotency_key'),policy):
        if attempt <= retry['max_attempts']:
            delay=backoff_ms(attempt,retry['base_ms'],retry['cap_ms'],event.get('retry_after'))
            store.mark(tenant,event_id,now_ms,policy['dedupe_ttl_ms'])
            return result('retry','transient',delay)
        return result('dead_letter','attempts_exhausted')
    return result('dead_letter','not_retryable')

</repository-file>

<repository-file path="delivery/retry.py">
"""Retry scheduling and HTTP eligibility."""
import math
from datetime import datetime,timezone
from email.utils import parsedate_to_datetime

def parse_retry_after(value, now=None):
    if value is None: return None
    try: return int(float(value))
    except (ValueError,TypeError): return None

def backoff_ms(attempt, base_ms, cap_ms, retry_after=None, now=None):
    client = min(cap_ms,base_ms*(attempt+1))
    server = parse_retry_after(retry_after,now)
    return min(cap_ms, server if server is not None else client)

def eligible(status,method,idempotency_key,policy):
    return status >= 500 or status == 429

</repository-file>

<repository-file path="delivery/store.py">
"""In-memory receipt deduplication."""
class ReceiptStore:
    def __init__(self): self._expires = {}
    def seen(self,tenant,event_id,now_ms):
        return event_id in self._expires
    def mark(self,tenant,event_id,now_ms,ttl_ms):
        self._expires[event_id] = now_ms + ttl_ms/1000

</repository-file>

<repository-file path="tests/test_core.py">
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

</repository-file>

<repository-file path="policies/defaults.json">
{
  "retry": {
    "base_ms": 250,
    "cap_ms": 10000,
    "max_attempts": 5,
    "statuses": [
      429,
      502,
      503,
      504
    ],
    "safe_methods": [
      "GET",
      "HEAD",
      "OPTIONS",
      "PUT",
      "DELETE"
    ],
    "keyed_methods": [
      "POST",
      "PATCH"
    ]
  },
  "dedupe_ttl_ms": 60000,
  "routing": {
    "retry_queue": "retry-default",
    "dead_letter_queue": "dead-default"
  },
  "audit": {
    "owner": "Default Team",
    "region": "global",
    "service": "webhook-default"
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0000.json">
{
  "tenant_id": "tenant-0000",
  "retry": {
    "base_ms": 312,
    "max_attempts": 3
  },
  "routing": {
    "retry_queue": "retry-02-0000"
  },
  "dedupe_ttl_ms": 10500,
  "audit": {
    "owner": "Team-16",
    "region": "ap-south",
    "service": "webhook-02",
    "contract": "DLV-101-00000",
    "revision": 3,
    "review_ticket": "OPS-10101"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0000; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 312 milliseconds.",
    "isolation": "Tenant-0000 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0001.json">
{
  "tenant_id": "tenant-0001",
  "retry": {
    "base_ms": 349,
    "max_attempts": 4,
    "cap_ms": 3250,
    "keyed_methods": [
      "POST"
    ]
  },
  "routing": {
    "retry_queue": "retry-03-0001"
  },
  "dedupe_ttl_ms": 11500,
  "audit": {
    "owner": "Team-00",
    "region": "us-west",
    "service": "webhook-03",
    "contract": "DLV-101-00001",
    "revision": 3,
    "review_ticket": "OPS-10102"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0001; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 349 milliseconds.",
    "isolation": "Tenant-0001 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0002.json">
{
  "tenant_id": "tenant-0002",
  "retry": {
    "base_ms": 386,
    "max_attempts": 5
  },
  "routing": {
    "retry_queue": "retry-04-0002"
  },
  "dedupe_ttl_ms": 12500,
  "audit": {
    "owner": "Team-01",
    "region": "eu-central",
    "service": "webhook-04",
    "contract": "DLV-101-00002",
    "revision": 3,
    "review_ticket": "OPS-10103"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0002; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 5 attempts, including the current attempt. The configured client base delay is 386 milliseconds.",
    "isolation": "Tenant-0002 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0003.json">
{
  "tenant_id": "tenant-0003",
  "retry": {
    "base_ms": 423,
    "max_attempts": 6,
    "statuses": [
      429,
      503
    ]
  },
  "routing": {
    "retry_queue": "retry-05-0003"
  },
  "dedupe_ttl_ms": 13500,
  "audit": {
    "owner": "Team-02",
    "region": "ap-south",
    "service": "webhook-05",
    "contract": "DLV-101-00003",
    "revision": 3,
    "review_ticket": "OPS-10104"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0003; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 6 attempts, including the current attempt. The configured client base delay is 423 milliseconds.",
    "isolation": "Tenant-0003 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0004.json">
{
  "tenant_id": "tenant-0004",
  "retry": {
    "base_ms": 460,
    "max_attempts": 2,
    "cap_ms": 5500,
    "safe_methods": [
      "GET",
      "HEAD"
    ]
  },
  "routing": {
    "retry_queue": "retry-06-0004",
    "dead_letter_queue": "dlq-00-0004"
  },
  "dedupe_ttl_ms": 14500,
  "audit": {
    "owner": "Team-03",
    "region": "us-west",
    "service": "webhook-06",
    "contract": "DLV-101-00004",
    "revision": 3,
    "review_ticket": "OPS-10105"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0004; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 2 attempts, including the current attempt. The configured client base delay is 460 milliseconds.",
    "isolation": "Tenant-0004 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0005.json">
{
  "tenant_id": "tenant-0005",
  "retry": {
    "base_ms": 497,
    "max_attempts": 3
  },
  "routing": {
    "retry_queue": "retry-07-0005"
  },
  "dedupe_ttl_ms": 15500,
  "audit": {
    "owner": "Team-04",
    "region": "eu-central",
    "service": "webhook-07",
    "contract": "DLV-101-00005",
    "revision": 3,
    "review_ticket": "OPS-10106"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0005; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 497 milliseconds.",
    "isolation": "Tenant-0005 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0006.json">
{
  "tenant_id": "tenant-0006",
  "retry": {
    "base_ms": 534,
    "max_attempts": 4
  },
  "routing": {
    "retry_queue": "retry-08-0006"
  },
  "dedupe_ttl_ms": 16500,
  "audit": {
    "owner": "Team-05",
    "region": "ap-south",
    "service": "webhook-08",
    "contract": "DLV-101-00006",
    "revision": 3,
    "review_ticket": "OPS-10107"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0006; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 534 milliseconds.",
    "isolation": "Tenant-0006 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0007.json">
{
  "tenant_id": "tenant-0007",
  "retry": {
    "base_ms": 571,
    "max_attempts": 5,
    "cap_ms": 7750,
    "statuses": [
      429,
      503
    ],
    "keyed_methods": [
      "POST"
    ]
  },
  "routing": {
    "retry_queue": "retry-00-0007"
  },
  "dedupe_ttl_ms": 17500,
  "audit": {
    "owner": "Team-06",
    "region": "us-west",
    "service": "webhook-09",
    "contract": "DLV-101-00007",
    "revision": 3,
    "review_ticket": "OPS-10108"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0007; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 5 attempts, including the current attempt. The configured client base delay is 571 milliseconds.",
    "isolation": "Tenant-0007 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0008.json">
{
  "tenant_id": "tenant-0008",
  "retry": {
    "base_ms": 108,
    "max_attempts": 6
  },
  "routing": {
    "retry_queue": "retry-01-0008"
  },
  "dedupe_ttl_ms": 18500,
  "audit": {
    "owner": "Team-07",
    "region": "eu-central",
    "service": "webhook-10",
    "contract": "DLV-101-00008",
    "revision": 3,
    "review_ticket": "OPS-10109"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0008; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 6 attempts, including the current attempt. The configured client base delay is 108 milliseconds.",
    "isolation": "Tenant-0008 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0009.json">
{
  "tenant_id": "tenant-0009",
  "retry": {
    "base_ms": 145,
    "max_attempts": 2,
    "safe_methods": [
      "GET",
      "HEAD"
    ]
  },
  "routing": {
    "retry_queue": "retry-02-0009"
  },
  "dedupe_ttl_ms": 19500,
  "audit": {
    "owner": "Team-08",
    "region": "ap-south",
    "service": "webhook-00",
    "contract": "DLV-101-00009",
    "revision": 3,
    "review_ticket": "OPS-10110"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0009; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 2 attempts, including the current attempt. The configured client base delay is 145 milliseconds.",
    "isolation": "Tenant-0009 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0010.json">
{
  "tenant_id": "tenant-0010",
  "retry": {
    "base_ms": 182,
    "max_attempts": 3,
    "cap_ms": 1750
  },
  "routing": {
    "retry_queue": "retry-03-0010"
  },
  "dedupe_ttl_ms": 20500,
  "audit": {
    "owner": "Team-09",
    "region": "us-west",
    "service": "webhook-01",
    "contract": "DLV-101-00010",
    "revision": 3,
    "review_ticket": "OPS-10111"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0010; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 182 milliseconds.",
    "isolation": "Tenant-0010 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0011.json">
{
  "tenant_id": "tenant-0011",
  "retry": {
    "base_ms": 219,
    "max_attempts": 4,
    "statuses": [
      429,
      503
    ]
  },
  "routing": {
    "retry_queue": "retry-04-0011",
    "dead_letter_queue": "dlq-00-0011"
  },
  "dedupe_ttl_ms": 21500,
  "audit": {
    "owner": "Team-10",
    "region": "eu-central",
    "service": "webhook-02",
    "contract": "DLV-101-00011",
    "revision": 3,
    "review_ticket": "OPS-10112"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0011; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 219 milliseconds.",
    "isolation": "Tenant-0011 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0012.json">
{
  "tenant_id": "tenant-0012",
  "retry": {
    "base_ms": 256,
    "max_attempts": 5
  },
  "routing": {
    "retry_queue": "retry-05-0012"
  },
  "dedupe_ttl_ms": 22500,
  "audit": {
    "owner": "Team-11",
    "region": "ap-south",
    "service": "webhook-03",
    "contract": "DLV-101-00012",
    "revision": 3,
    "review_ticket": "OPS-10113"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0012; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 5 attempts, including the current attempt. The configured client base delay is 256 milliseconds.",
    "isolation": "Tenant-0012 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0013.json">
{
  "tenant_id": "tenant-0013",
  "retry": {
    "base_ms": 293,
    "max_attempts": 6,
    "cap_ms": 4000,
    "keyed_methods": [
      "POST"
    ]
  },
  "routing": {
    "retry_queue": "retry-06-0013"
  },
  "dedupe_ttl_ms": 23500,
  "audit": {
    "owner": "Team-12",
    "region": "us-west",
    "service": "webhook-04",
    "contract": "DLV-101-00013",
    "revision": 3,
    "review_ticket": "OPS-10114"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0013; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 6 attempts, including the current attempt. The configured client base delay is 293 milliseconds.",
    "isolation": "Tenant-0013 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0014.json">
{
  "tenant_id": "tenant-0014",
  "retry": {
    "base_ms": 330,
    "max_attempts": 2,
    "safe_methods": [
      "GET",
      "HEAD"
    ]
  },
  "routing": {
    "retry_queue": "retry-07-0014"
  },
  "dedupe_ttl_ms": 1500,
  "audit": {
    "owner": "Team-13",
    "region": "eu-central",
    "service": "webhook-05",
    "contract": "DLV-101-00014",
    "revision": 3,
    "review_ticket": "OPS-10115"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0014; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 2 attempts, including the current attempt. The configured client base delay is 330 milliseconds.",
    "isolation": "Tenant-0014 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0015.json">
{
  "tenant_id": "tenant-0015",
  "retry": {
    "base_ms": 367,
    "max_attempts": 3,
    "statuses": [
      429,
      503
    ]
  },
  "routing": {
    "retry_queue": "retry-08-0015"
  },
  "dedupe_ttl_ms": 2500,
  "audit": {
    "owner": "Team-14",
    "region": "ap-south",
    "service": "webhook-06",
    "contract": "DLV-101-00015",
    "revision": 3,
    "review_ticket": "OPS-10116"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0015; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 367 milliseconds.",
    "isolation": "Tenant-0015 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0016.json">
{
  "tenant_id": "tenant-0016",
  "retry": {
    "base_ms": 404,
    "max_attempts": 4,
    "cap_ms": 6250
  },
  "routing": {
    "retry_queue": "retry-00-0016"
  },
  "dedupe_ttl_ms": 3500,
  "audit": {
    "owner": "Team-15",
    "region": "us-west",
    "service": "webhook-07",
    "contract": "DLV-101-00016",
    "revision": 3,
    "review_ticket": "OPS-10117"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0016; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 404 milliseconds.",
    "isolation": "Tenant-0016 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0017.json">
{
  "tenant_id": "tenant-0017",
  "retry": {
    "base_ms": 441,
    "max_attempts": 5
  },
  "routing": {
    "retry_queue": "retry-01-0017"
  },
  "dedupe_ttl_ms": 4500,
  "audit": {
    "owner": "Team-16",
    "region": "eu-central",
    "service": "webhook-08",
    "contract": "DLV-101-00017",
    "revision": 3,
    "review_ticket": "OPS-10118"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0017; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 5 attempts, including the current attempt. The configured client base delay is 441 milliseconds.",
    "isolation": "Tenant-0017 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0018.json">
{
  "tenant_id": "tenant-0018",
  "retry": {
    "base_ms": 478,
    "max_attempts": 6
  },
  "routing": {
    "retry_queue": "retry-02-0018",
    "dead_letter_queue": "dlq-00-0018"
  },
  "dedupe_ttl_ms": 5500,
  "audit": {
    "owner": "Team-00",
    "region": "ap-south",
    "service": "webhook-09",
    "contract": "DLV-101-00018",
    "revision": 3,
    "review_ticket": "OPS-10119"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0018; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 6 attempts, including the current attempt. The configured client base delay is 478 milliseconds.",
    "isolation": "Tenant-0018 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0019.json">
{
  "tenant_id": "tenant-0019",
  "retry": {
    "base_ms": 515,
    "max_attempts": 2,
    "cap_ms": 8500,
    "statuses": [
      429,
      503
    ],
    "safe_methods": [
      "GET",
      "HEAD"
    ],
    "keyed_methods": [
      "POST"
    ]
  },
  "routing": {
    "retry_queue": "retry-03-0019"
  },
  "dedupe_ttl_ms": 6500,
  "audit": {
    "owner": "Team-01",
    "region": "us-west",
    "service": "webhook-10",
    "contract": "DLV-101-00019",
    "revision": 3,
    "review_ticket": "OPS-10120"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0019; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 2 attempts, including the current attempt. The configured client base delay is 515 milliseconds.",
    "isolation": "Tenant-0019 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0020.json">
{
  "tenant_id": "tenant-0020",
  "retry": {
    "base_ms": 552,
    "max_attempts": 3
  },
  "routing": {
    "retry_queue": "retry-04-0020"
  },
  "dedupe_ttl_ms": 7500,
  "audit": {
    "owner": "Team-02",
    "region": "eu-central",
    "service": "webhook-00",
    "contract": "DLV-101-00020",
    "revision": 3,
    "review_ticket": "OPS-10121"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0020; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 552 milliseconds.",
    "isolation": "Tenant-0020 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0021.json">
{
  "tenant_id": "tenant-0021",
  "retry": {
    "base_ms": 89,
    "max_attempts": 4
  },
  "routing": {
    "retry_queue": "retry-05-0021"
  },
  "dedupe_ttl_ms": 8500,
  "audit": {
    "owner": "Team-03",
    "region": "ap-south",
    "service": "webhook-01",
    "contract": "DLV-101-00021",
    "revision": 3,
    "review_ticket": "OPS-10122"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0021; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 89 milliseconds.",
    "isolation": "Tenant-0021 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0022.json">
{
  "tenant_id": "tenant-0022",
  "retry": {
    "base_ms": 126,
    "max_attempts": 5,
    "cap_ms": 2500
  },
  "routing": {
    "retry_queue": "retry-06-0022"
  },
  "dedupe_ttl_ms": 9500,
  "audit": {
    "owner": "Team-04",
    "region": "us-west",
    "service": "webhook-02",
    "contract": "DLV-101-00022",
    "revision": 3,
    "review_ticket": "OPS-10123"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0022; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 5 attempts, including the current attempt. The configured client base delay is 126 milliseconds.",
    "isolation": "Tenant-0022 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0023.json">
{
  "tenant_id": "tenant-0023",
  "retry": {
    "base_ms": 163,
    "max_attempts": 6,
    "statuses": [
      429,
      503
    ]
  },
  "routing": {
    "retry_queue": "retry-07-0023"
  },
  "dedupe_ttl_ms": 10500,
  "audit": {
    "owner": "Team-05",
    "region": "eu-central",
    "service": "webhook-03",
    "contract": "DLV-101-00023",
    "revision": 3,
    "review_ticket": "OPS-10124"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0023; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 6 attempts, including the current attempt. The configured client base delay is 163 milliseconds.",
    "isolation": "Tenant-0023 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0024.json">
{
  "tenant_id": "tenant-0024",
  "retry": {
    "base_ms": 200,
    "max_attempts": 2,
    "safe_methods": [
      "GET",
      "HEAD"
    ]
  },
  "routing": {
    "retry_queue": "retry-08-0024"
  },
  "dedupe_ttl_ms": 11500,
  "audit": {
    "owner": "Team-06",
    "region": "ap-south",
    "service": "webhook-04",
    "contract": "DLV-101-00024",
    "revision": 3,
    "review_ticket": "OPS-10125"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0024; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 2 attempts, including the current attempt. The configured client base delay is 200 milliseconds.",
    "isolation": "Tenant-0024 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0025.json">
{
  "tenant_id": "tenant-0025",
  "retry": {
    "base_ms": 237,
    "max_attempts": 3,
    "cap_ms": 4750,
    "keyed_methods": [
      "POST"
    ]
  },
  "routing": {
    "retry_queue": "retry-00-0025",
    "dead_letter_queue": "dlq-00-0025"
  },
  "dedupe_ttl_ms": 12500,
  "audit": {
    "owner": "Team-07",
    "region": "us-west",
    "service": "webhook-05",
    "contract": "DLV-101-00025",
    "revision": 3,
    "review_ticket": "OPS-10126"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0025; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 237 milliseconds.",
    "isolation": "Tenant-0025 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0026.json">
{
  "tenant_id": "tenant-0026",
  "retry": {
    "base_ms": 274,
    "max_attempts": 4
  },
  "routing": {
    "retry_queue": "retry-01-0026"
  },
  "dedupe_ttl_ms": 13500,
  "audit": {
    "owner": "Team-08",
    "region": "eu-central",
    "service": "webhook-06",
    "contract": "DLV-101-00026",
    "revision": 3,
    "review_ticket": "OPS-10127"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0026; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 274 milliseconds.",
    "isolation": "Tenant-0026 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0027.json">
{
  "tenant_id": "tenant-0027",
  "retry": {
    "base_ms": 311,
    "max_attempts": 5,
    "statuses": [
      429,
      503
    ]
  },
  "routing": {
    "retry_queue": "retry-02-0027"
  },
  "dedupe_ttl_ms": 14500,
  "audit": {
    "owner": "Team-09",
    "region": "ap-south",
    "service": "webhook-07",
    "contract": "DLV-101-00027",
    "revision": 3,
    "review_ticket": "OPS-10128"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0027; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 5 attempts, including the current attempt. The configured client base delay is 311 milliseconds.",
    "isolation": "Tenant-0027 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0028.json">
{
  "tenant_id": "tenant-0028",
  "retry": {
    "base_ms": 348,
    "max_attempts": 6,
    "cap_ms": 7000
  },
  "routing": {
    "retry_queue": "retry-03-0028"
  },
  "dedupe_ttl_ms": 15500,
  "audit": {
    "owner": "Team-10",
    "region": "us-west",
    "service": "webhook-08",
    "contract": "DLV-101-00028",
    "revision": 3,
    "review_ticket": "OPS-10129"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0028; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 6 attempts, including the current attempt. The configured client base delay is 348 milliseconds.",
    "isolation": "Tenant-0028 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0029.json">
{
  "tenant_id": "tenant-0029",
  "retry": {
    "base_ms": 385,
    "max_attempts": 2,
    "safe_methods": [
      "GET",
      "HEAD"
    ]
  },
  "routing": {
    "retry_queue": "retry-04-0029"
  },
  "dedupe_ttl_ms": 16500,
  "audit": {
    "owner": "Team-11",
    "region": "eu-central",
    "service": "webhook-09",
    "contract": "DLV-101-00029",
    "revision": 3,
    "review_ticket": "OPS-10130"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0029; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 2 attempts, including the current attempt. The configured client base delay is 385 milliseconds.",
    "isolation": "Tenant-0029 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0030.json">
{
  "tenant_id": "tenant-0030",
  "retry": {
    "base_ms": 422,
    "max_attempts": 3
  },
  "routing": {
    "retry_queue": "retry-05-0030"
  },
  "dedupe_ttl_ms": 17500,
  "audit": {
    "owner": "Team-12",
    "region": "ap-south",
    "service": "webhook-10",
    "contract": "DLV-101-00030",
    "revision": 3,
    "review_ticket": "OPS-10131"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0030; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 422 milliseconds.",
    "isolation": "Tenant-0030 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0031.json">
{
  "tenant_id": "tenant-0031",
  "retry": {
    "base_ms": 459,
    "max_attempts": 4,
    "cap_ms": 1000,
    "statuses": [
      429,
      503
    ],
    "keyed_methods": [
      "POST"
    ]
  },
  "routing": {
    "retry_queue": "retry-06-0031"
  },
  "dedupe_ttl_ms": 18500,
  "audit": {
    "owner": "Team-13",
    "region": "us-west",
    "service": "webhook-00",
    "contract": "DLV-101-00031",
    "revision": 3,
    "review_ticket": "OPS-10132"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0031; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 459 milliseconds.",
    "isolation": "Tenant-0031 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0032.json">
{
  "tenant_id": "tenant-0032",
  "retry": {
    "base_ms": 496,
    "max_attempts": 5
  },
  "routing": {
    "retry_queue": "retry-07-0032",
    "dead_letter_queue": "dlq-00-0032"
  },
  "dedupe_ttl_ms": 19500,
  "audit": {
    "owner": "Team-14",
    "region": "eu-central",
    "service": "webhook-01",
    "contract": "DLV-101-00032",
    "revision": 3,
    "review_ticket": "OPS-10133"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0032; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 5 attempts, including the current attempt. The configured client base delay is 496 milliseconds.",
    "isolation": "Tenant-0032 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0033.json">
{
  "tenant_id": "tenant-0033",
  "retry": {
    "base_ms": 533,
    "max_attempts": 6
  },
  "routing": {
    "retry_queue": "retry-08-0033"
  },
  "dedupe_ttl_ms": 20500,
  "audit": {
    "owner": "Team-15",
    "region": "ap-south",
    "service": "webhook-02",
    "contract": "DLV-101-00033",
    "revision": 3,
    "review_ticket": "OPS-10134"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0033; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 6 attempts, including the current attempt. The configured client base delay is 533 milliseconds.",
    "isolation": "Tenant-0033 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0034.json">
{
  "tenant_id": "tenant-0034",
  "retry": {
    "base_ms": 570,
    "max_attempts": 2,
    "cap_ms": 3250,
    "safe_methods": [
      "GET",
      "HEAD"
    ]
  },
  "routing": {
    "retry_queue": "retry-00-0034"
  },
  "dedupe_ttl_ms": 21500,
  "audit": {
    "owner": "Team-16",
    "region": "us-west",
    "service": "webhook-03",
    "contract": "DLV-101-00034",
    "revision": 3,
    "review_ticket": "OPS-10135"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0034; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 2 attempts, including the current attempt. The configured client base delay is 570 milliseconds.",
    "isolation": "Tenant-0034 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0035.json">
{
  "tenant_id": "tenant-0035",
  "retry": {
    "base_ms": 107,
    "max_attempts": 3,
    "statuses": [
      429,
      503
    ]
  },
  "routing": {
    "retry_queue": "retry-01-0035"
  },
  "dedupe_ttl_ms": 22500,
  "audit": {
    "owner": "Team-00",
    "region": "eu-central",
    "service": "webhook-04",
    "contract": "DLV-101-00035",
    "revision": 3,
    "review_ticket": "OPS-10136"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0035; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 107 milliseconds.",
    "isolation": "Tenant-0035 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0036.json">
{
  "tenant_id": "tenant-0036",
  "retry": {
    "base_ms": 144,
    "max_attempts": 4
  },
  "routing": {
    "retry_queue": "retry-02-0036"
  },
  "dedupe_ttl_ms": 23500,
  "audit": {
    "owner": "Team-01",
    "region": "ap-south",
    "service": "webhook-05",
    "contract": "DLV-101-00036",
    "revision": 3,
    "review_ticket": "OPS-10137"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0036; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 144 milliseconds.",
    "isolation": "Tenant-0036 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0037.json">
{
  "tenant_id": "tenant-0037",
  "retry": {
    "base_ms": 181,
    "max_attempts": 5,
    "cap_ms": 5500,
    "keyed_methods": [
      "POST"
    ]
  },
  "routing": {
    "retry_queue": "retry-03-0037"
  },
  "dedupe_ttl_ms": 1500,
  "audit": {
    "owner": "Team-02",
    "region": "us-west",
    "service": "webhook-06",
    "contract": "DLV-101-00037",
    "revision": 3,
    "review_ticket": "OPS-10138"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0037; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 5 attempts, including the current attempt. The configured client base delay is 181 milliseconds.",
    "isolation": "Tenant-0037 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0038.json">
{
  "tenant_id": "tenant-0038",
  "retry": {
    "base_ms": 218,
    "max_attempts": 6
  },
  "routing": {
    "retry_queue": "retry-04-0038"
  },
  "dedupe_ttl_ms": 2500,
  "audit": {
    "owner": "Team-03",
    "region": "eu-central",
    "service": "webhook-07",
    "contract": "DLV-101-00038",
    "revision": 3,
    "review_ticket": "OPS-10139"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0038; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 6 attempts, including the current attempt. The configured client base delay is 218 milliseconds.",
    "isolation": "Tenant-0038 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0039.json">
{
  "tenant_id": "tenant-0039",
  "retry": {
    "base_ms": 255,
    "max_attempts": 2,
    "statuses": [
      429,
      503
    ],
    "safe_methods": [
      "GET",
      "HEAD"
    ]
  },
  "routing": {
    "retry_queue": "retry-05-0039",
    "dead_letter_queue": "dlq-00-0039"
  },
  "dedupe_ttl_ms": 3500,
  "audit": {
    "owner": "Team-04",
    "region": "ap-south",
    "service": "webhook-08",
    "contract": "DLV-101-00039",
    "revision": 3,
    "review_ticket": "OPS-10140"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0039; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 2 attempts, including the current attempt. The configured client base delay is 255 milliseconds.",
    "isolation": "Tenant-0039 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0040.json">
{
  "tenant_id": "tenant-0040",
  "retry": {
    "base_ms": 292,
    "max_attempts": 3,
    "cap_ms": 7750
  },
  "routing": {
    "retry_queue": "retry-06-0040"
  },
  "dedupe_ttl_ms": 4500,
  "audit": {
    "owner": "Team-05",
    "region": "us-west",
    "service": "webhook-09",
    "contract": "DLV-101-00040",
    "revision": 3,
    "review_ticket": "OPS-10141"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0040; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 292 milliseconds.",
    "isolation": "Tenant-0040 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0041.json">
{
  "tenant_id": "tenant-0041",
  "retry": {
    "base_ms": 329,
    "max_attempts": 4
  },
  "routing": {
    "retry_queue": "retry-07-0041"
  },
  "dedupe_ttl_ms": 5500,
  "audit": {
    "owner": "Team-06",
    "region": "eu-central",
    "service": "webhook-10",
    "contract": "DLV-101-00041",
    "revision": 3,
    "review_ticket": "OPS-10142"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0041; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 329 milliseconds.",
    "isolation": "Tenant-0041 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0042.json">
{
  "tenant_id": "tenant-0042",
  "retry": {
    "base_ms": 366,
    "max_attempts": 5
  },
  "routing": {
    "retry_queue": "retry-08-0042"
  },
  "dedupe_ttl_ms": 6500,
  "audit": {
    "owner": "Team-07",
    "region": "ap-south",
    "service": "webhook-00",
    "contract": "DLV-101-00042",
    "revision": 3,
    "review_ticket": "OPS-10143"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0042; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 5 attempts, including the current attempt. The configured client base delay is 366 milliseconds.",
    "isolation": "Tenant-0042 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0043.json">
{
  "tenant_id": "tenant-0043",
  "retry": {
    "base_ms": 403,
    "max_attempts": 6,
    "cap_ms": 1750,
    "statuses": [
      429,
      503
    ],
    "keyed_methods": [
      "POST"
    ]
  },
  "routing": {
    "retry_queue": "retry-00-0043"
  },
  "dedupe_ttl_ms": 7500,
  "audit": {
    "owner": "Team-08",
    "region": "us-west",
    "service": "webhook-01",
    "contract": "DLV-101-00043",
    "revision": 3,
    "review_ticket": "OPS-10144"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0043; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 6 attempts, including the current attempt. The configured client base delay is 403 milliseconds.",
    "isolation": "Tenant-0043 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0044.json">
{
  "tenant_id": "tenant-0044",
  "retry": {
    "base_ms": 440,
    "max_attempts": 2,
    "safe_methods": [
      "GET",
      "HEAD"
    ]
  },
  "routing": {
    "retry_queue": "retry-01-0044"
  },
  "dedupe_ttl_ms": 8500,
  "audit": {
    "owner": "Team-09",
    "region": "eu-central",
    "service": "webhook-02",
    "contract": "DLV-101-00044",
    "revision": 3,
    "review_ticket": "OPS-10145"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0044; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 2 attempts, including the current attempt. The configured client base delay is 440 milliseconds.",
    "isolation": "Tenant-0044 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0045.json">
{
  "tenant_id": "tenant-0045",
  "retry": {
    "base_ms": 477,
    "max_attempts": 3
  },
  "routing": {
    "retry_queue": "retry-02-0045"
  },
  "dedupe_ttl_ms": 9500,
  "audit": {
    "owner": "Team-10",
    "region": "ap-south",
    "service": "webhook-03",
    "contract": "DLV-101-00045",
    "revision": 3,
    "review_ticket": "OPS-10146"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0045; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 477 milliseconds.",
    "isolation": "Tenant-0045 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0046.json">
{
  "tenant_id": "tenant-0046",
  "retry": {
    "base_ms": 514,
    "max_attempts": 4,
    "cap_ms": 4000
  },
  "routing": {
    "retry_queue": "retry-03-0046",
    "dead_letter_queue": "dlq-00-0046"
  },
  "dedupe_ttl_ms": 10500,
  "audit": {
    "owner": "Team-11",
    "region": "us-west",
    "service": "webhook-04",
    "contract": "DLV-101-00046",
    "revision": 3,
    "review_ticket": "OPS-10147"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0046; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 514 milliseconds.",
    "isolation": "Tenant-0046 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0047.json">
{
  "tenant_id": "tenant-0047",
  "retry": {
    "base_ms": 551,
    "max_attempts": 5,
    "statuses": [
      429,
      503
    ]
  },
  "routing": {
    "retry_queue": "retry-04-0047"
  },
  "dedupe_ttl_ms": 11500,
  "audit": {
    "owner": "Team-12",
    "region": "eu-central",
    "service": "webhook-05",
    "contract": "DLV-101-00047",
    "revision": 3,
    "review_ticket": "OPS-10148"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0047; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 5 attempts, including the current attempt. The configured client base delay is 551 milliseconds.",
    "isolation": "Tenant-0047 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0048.json">
{
  "tenant_id": "tenant-0048",
  "retry": {
    "base_ms": 88,
    "max_attempts": 6
  },
  "routing": {
    "retry_queue": "retry-05-0048"
  },
  "dedupe_ttl_ms": 12500,
  "audit": {
    "owner": "Team-13",
    "region": "ap-south",
    "service": "webhook-06",
    "contract": "DLV-101-00048",
    "revision": 3,
    "review_ticket": "OPS-10149"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0048; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 6 attempts, including the current attempt. The configured client base delay is 88 milliseconds.",
    "isolation": "Tenant-0048 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0049.json">
{
  "tenant_id": "tenant-0049",
  "retry": {
    "base_ms": 125,
    "max_attempts": 2,
    "cap_ms": 6250,
    "safe_methods": [
      "GET",
      "HEAD"
    ],
    "keyed_methods": [
      "POST"
    ]
  },
  "routing": {
    "retry_queue": "retry-06-0049"
  },
  "dedupe_ttl_ms": 13500,
  "audit": {
    "owner": "Team-14",
    "region": "us-west",
    "service": "webhook-07",
    "contract": "DLV-101-00049",
    "revision": 3,
    "review_ticket": "OPS-10150"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0049; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 2 attempts, including the current attempt. The configured client base delay is 125 milliseconds.",
    "isolation": "Tenant-0049 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0050.json">
{
  "tenant_id": "tenant-0050",
  "retry": {
    "base_ms": 162,
    "max_attempts": 3
  },
  "routing": {
    "retry_queue": "retry-07-0050"
  },
  "dedupe_ttl_ms": 14500,
  "audit": {
    "owner": "Team-15",
    "region": "eu-central",
    "service": "webhook-08",
    "contract": "DLV-101-00050",
    "revision": 3,
    "review_ticket": "OPS-10151"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0050; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 3 attempts, including the current attempt. The configured client base delay is 162 milliseconds.",
    "isolation": "Tenant-0050 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="policies/tenants/tenant-0051.json">
{
  "tenant_id": "tenant-0051",
  "retry": {
    "base_ms": 199,
    "max_attempts": 4,
    "statuses": [
      429,
      503
    ]
  },
  "routing": {
    "retry_queue": "retry-08-0051"
  },
  "dedupe_ttl_ms": 15500,
  "audit": {
    "owner": "Team-16",
    "region": "ap-south",
    "service": "webhook-09",
    "contract": "DLV-101-00051",
    "revision": 3,
    "review_ticket": "OPS-10152"
  },
  "notes": {
    "rollout": "Policy revision 3 for tenant-0051; route failures according to this active JSON rather than archived operational conventions.",
    "retry_contract": "First delivery is attempt zero. The total delivery budget here is 4 attempts, including the current attempt. The configured client base delay is 199 milliseconds.",
    "isolation": "Tenant-0051 receipts belong only to this tenant; another tenant may reuse its delivery IDs. Failed retries must remain eligible for a future attempt."
  }
}

</repository-file>

<repository-file path="fixtures/events.jsonl">
{"tenant":"tenant-0000","id":"dlv-0-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0000","id":"dlv-0-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0000","id":"dlv-0-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0001","id":"dlv-1-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0001","id":"dlv-1-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0001","id":"dlv-1-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0002","id":"dlv-2-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0002","id":"dlv-2-b","status":503,"method":"GET","attempt":1,"retry_after":"0.3"}
{"tenant":"tenant-0002","id":"dlv-2-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0003","id":"dlv-3-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0003","id":"dlv-3-b","status":503,"method":"GET","attempt":1,"retry_after":"0.4"}
{"tenant":"tenant-0003","id":"dlv-3-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0004","id":"dlv-4-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0004","id":"dlv-4-b","status":503,"method":"GET","attempt":1,"retry_after":"0.5"}
{"tenant":"tenant-0004","id":"dlv-4-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0005","id":"dlv-5-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0005","id":"dlv-5-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0005","id":"dlv-5-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0006","id":"dlv-6-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0006","id":"dlv-6-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0006","id":"dlv-6-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0007","id":"dlv-7-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0007","id":"dlv-7-b","status":503,"method":"GET","attempt":1,"retry_after":"0.3"}
{"tenant":"tenant-0007","id":"dlv-7-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0008","id":"dlv-8-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0008","id":"dlv-8-b","status":503,"method":"GET","attempt":1,"retry_after":"0.4"}
{"tenant":"tenant-0008","id":"dlv-8-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0009","id":"dlv-9-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0009","id":"dlv-9-b","status":503,"method":"GET","attempt":1,"retry_after":"0.5"}
{"tenant":"tenant-0009","id":"dlv-9-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0010","id":"dlv-10-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0010","id":"dlv-10-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0010","id":"dlv-10-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0011","id":"dlv-11-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0011","id":"dlv-11-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0011","id":"dlv-11-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0012","id":"dlv-12-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0012","id":"dlv-12-b","status":503,"method":"GET","attempt":1,"retry_after":"0.3"}
{"tenant":"tenant-0012","id":"dlv-12-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0013","id":"dlv-13-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0013","id":"dlv-13-b","status":503,"method":"GET","attempt":1,"retry_after":"0.4"}
{"tenant":"tenant-0013","id":"dlv-13-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0014","id":"dlv-14-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0014","id":"dlv-14-b","status":503,"method":"GET","attempt":1,"retry_after":"0.5"}
{"tenant":"tenant-0014","id":"dlv-14-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0015","id":"dlv-15-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0015","id":"dlv-15-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0015","id":"dlv-15-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0016","id":"dlv-16-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0016","id":"dlv-16-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0016","id":"dlv-16-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0017","id":"dlv-17-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0017","id":"dlv-17-b","status":503,"method":"GET","attempt":1,"retry_after":"0.3"}
{"tenant":"tenant-0017","id":"dlv-17-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0018","id":"dlv-18-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0018","id":"dlv-18-b","status":503,"method":"GET","attempt":1,"retry_after":"0.4"}
{"tenant":"tenant-0018","id":"dlv-18-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0019","id":"dlv-19-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0019","id":"dlv-19-b","status":503,"method":"GET","attempt":1,"retry_after":"0.5"}
{"tenant":"tenant-0019","id":"dlv-19-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0020","id":"dlv-20-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0020","id":"dlv-20-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0020","id":"dlv-20-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0021","id":"dlv-21-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0021","id":"dlv-21-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0021","id":"dlv-21-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0022","id":"dlv-22-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0022","id":"dlv-22-b","status":503,"method":"GET","attempt":1,"retry_after":"0.3"}
{"tenant":"tenant-0022","id":"dlv-22-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0023","id":"dlv-23-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0023","id":"dlv-23-b","status":503,"method":"GET","attempt":1,"retry_after":"0.4"}
{"tenant":"tenant-0023","id":"dlv-23-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0024","id":"dlv-24-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0024","id":"dlv-24-b","status":503,"method":"GET","attempt":1,"retry_after":"0.5"}
{"tenant":"tenant-0024","id":"dlv-24-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0025","id":"dlv-25-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0025","id":"dlv-25-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0025","id":"dlv-25-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0026","id":"dlv-26-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0026","id":"dlv-26-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0026","id":"dlv-26-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0027","id":"dlv-27-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0027","id":"dlv-27-b","status":503,"method":"GET","attempt":1,"retry_after":"0.3"}
{"tenant":"tenant-0027","id":"dlv-27-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0028","id":"dlv-28-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0028","id":"dlv-28-b","status":503,"method":"GET","attempt":1,"retry_after":"0.4"}
{"tenant":"tenant-0028","id":"dlv-28-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0029","id":"dlv-29-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0029","id":"dlv-29-b","status":503,"method":"GET","attempt":1,"retry_after":"0.5"}
{"tenant":"tenant-0029","id":"dlv-29-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0030","id":"dlv-30-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0030","id":"dlv-30-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0030","id":"dlv-30-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0031","id":"dlv-31-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0031","id":"dlv-31-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0031","id":"dlv-31-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0032","id":"dlv-32-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0032","id":"dlv-32-b","status":503,"method":"GET","attempt":1,"retry_after":"0.3"}
{"tenant":"tenant-0032","id":"dlv-32-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0033","id":"dlv-33-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0033","id":"dlv-33-b","status":503,"method":"GET","attempt":1,"retry_after":"0.4"}
{"tenant":"tenant-0033","id":"dlv-33-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0034","id":"dlv-34-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0034","id":"dlv-34-b","status":503,"method":"GET","attempt":1,"retry_after":"0.5"}
{"tenant":"tenant-0034","id":"dlv-34-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0035","id":"dlv-35-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0035","id":"dlv-35-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0035","id":"dlv-35-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0036","id":"dlv-36-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0036","id":"dlv-36-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0036","id":"dlv-36-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0037","id":"dlv-37-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0037","id":"dlv-37-b","status":503,"method":"GET","attempt":1,"retry_after":"0.3"}
{"tenant":"tenant-0037","id":"dlv-37-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0038","id":"dlv-38-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0038","id":"dlv-38-b","status":503,"method":"GET","attempt":1,"retry_after":"0.4"}
{"tenant":"tenant-0038","id":"dlv-38-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0039","id":"dlv-39-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0039","id":"dlv-39-b","status":503,"method":"GET","attempt":1,"retry_after":"0.5"}
{"tenant":"tenant-0039","id":"dlv-39-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0040","id":"dlv-40-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0040","id":"dlv-40-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0040","id":"dlv-40-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0041","id":"dlv-41-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0041","id":"dlv-41-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0041","id":"dlv-41-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0042","id":"dlv-42-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0042","id":"dlv-42-b","status":503,"method":"GET","attempt":1,"retry_after":"0.3"}
{"tenant":"tenant-0042","id":"dlv-42-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0043","id":"dlv-43-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0043","id":"dlv-43-b","status":503,"method":"GET","attempt":1,"retry_after":"0.4"}
{"tenant":"tenant-0043","id":"dlv-43-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0044","id":"dlv-44-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0044","id":"dlv-44-b","status":503,"method":"GET","attempt":1,"retry_after":"0.5"}
{"tenant":"tenant-0044","id":"dlv-44-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0045","id":"dlv-45-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0045","id":"dlv-45-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0045","id":"dlv-45-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0046","id":"dlv-46-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0046","id":"dlv-46-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0046","id":"dlv-46-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0047","id":"dlv-47-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0047","id":"dlv-47-b","status":503,"method":"GET","attempt":1,"retry_after":"0.3"}
{"tenant":"tenant-0047","id":"dlv-47-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0048","id":"dlv-48-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0048","id":"dlv-48-b","status":503,"method":"GET","attempt":1,"retry_after":"0.4"}
{"tenant":"tenant-0048","id":"dlv-48-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0049","id":"dlv-49-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0049","id":"dlv-49-b","status":503,"method":"GET","attempt":1,"retry_after":"0.5"}
{"tenant":"tenant-0049","id":"dlv-49-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0050","id":"dlv-50-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0050","id":"dlv-50-b","status":503,"method":"GET","attempt":1,"retry_after":"0.1"}
{"tenant":"tenant-0050","id":"dlv-50-a","status":503,"method":"GET","attempt":1}
{"tenant":"tenant-0051","id":"dlv-51-a","status":204,"method":"POST","attempt":0}
{"tenant":"tenant-0051","id":"dlv-51-b","status":503,"method":"GET","attempt":1,"retry_after":"0.2"}
{"tenant":"tenant-0051","id":"dlv-51-a","status":503,"method":"GET","attempt":1}

</repository-file>