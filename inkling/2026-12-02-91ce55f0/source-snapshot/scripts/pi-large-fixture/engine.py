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
