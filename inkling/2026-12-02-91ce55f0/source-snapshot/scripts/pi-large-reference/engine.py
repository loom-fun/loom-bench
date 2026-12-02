from datetime import datetime,timezone
from .retry import eligible,backoff_ms
def process(event,policy,store,now_ms):
    tenant=event['tenant'];id=event['id'];attempt=event.get('attempt',0)
    if type(attempt) is not int or attempt<0:raise ValueError('attempt')
    def result(action,reason,delay=0):
        queue=policy['routing']['retry_queue'] if action=='retry' else policy['routing']['dead_letter_queue'] if action=='dead_letter' else None
        return dict(tenant=tenant,id=id,action=action,reason=reason,delay_ms=delay,due_ms=now_ms+delay if action=='retry' else None,queue=queue)
    if store.seen(tenant,id,now_ms):return result('duplicate','duplicate')
    if 200<=event['status']<300:
        store.mark(tenant,id,now_ms,policy['dedupe_ttl_ms']);return result('ack','delivered')
    if not eligible(event['status'],event.get('method','GET'),event.get('idempotency_key'),policy):return result('dead_letter','not_retryable')
    r=policy['retry']
    if attempt+1>=r['max_attempts']:return result('dead_letter','attempts_exhausted')
    return result('retry','transient',backoff_ms(attempt,r['base_ms'],r['cap_ms'],event.get('retry_after'),datetime.fromtimestamp(now_ms/1000,timezone.utc)))
