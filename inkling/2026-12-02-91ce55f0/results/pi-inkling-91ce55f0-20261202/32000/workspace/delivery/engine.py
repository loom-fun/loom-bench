"""Apply tenant policies to delivery results."""
from datetime import datetime, timezone
from .retry import eligible, backoff_ms


def process(event, policy, store, now_ms):
    tenant = event['tenant']
    event_id = event['id']
    attempt = event.get('attempt', 0)
    if isinstance(attempt, bool) or not isinstance(attempt, int) or attempt < 0:
        raise ValueError('attempt must be a nonnegative integer')

    routing = policy['routing']

    def result(action, reason, delay_ms=0):
        if action == 'retry':
            queue = routing['retry_queue']
            due_ms = now_ms + delay_ms
        elif action == 'ack' or action == 'duplicate':
            queue = None
            due_ms = None
        else:
            queue = routing['dead_letter_queue']
            due_ms = None
        return dict(
            tenant=tenant,
            id=event_id,
            action=action,
            reason=reason,
            delay_ms=delay_ms,
            due_ms=due_ms,
            queue=queue,
        )

    if store.seen(tenant, event_id, now_ms):
        return result('duplicate', 'duplicate')

    status = event['status']
    method = event.get('method', 'GET')
    if 200 <= status < 300:
        store.mark(tenant, event_id, now_ms, policy['dedupe_ttl_ms'])
        return result('ack', 'delivered')

    retry_cfg = policy['retry']
    if eligible(status, method, event.get('idempotency_key'), policy):
        if attempt + 1 >= retry_cfg['max_attempts']:
            return result('dead_letter', 'attempts_exhausted')
        now_dt = datetime.fromtimestamp(now_ms / 1000.0, tz=timezone.utc)
        delay = backoff_ms(
            attempt,
            retry_cfg['base_ms'],
            retry_cfg['cap_ms'],
            event.get('retry_after'),
            now_dt,
        )
        return result('retry', 'transient', delay)

    return result('dead_letter', 'not_retryable')
