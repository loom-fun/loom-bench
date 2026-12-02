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
