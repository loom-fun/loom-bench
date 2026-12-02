"""Retry scheduling and HTTP eligibility."""
import math
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


def parse_retry_after(value, now=None):
    if value is None:
        return None
    # Numeric input is interpreted as seconds.
    try:
        number = float(value)
    except (ValueError, TypeError):
        number = None
    if number is not None:
        if not math.isfinite(number):
            return None
        ms = number * 1000.0
        if ms <= 0:
            return 0
        return math.ceil(ms)
    # RFC HTTP-date input.
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    delta_ms = (parsed - now).total_seconds() * 1000.0
    if delta_ms <= 0:
        return 0
    return math.ceil(delta_ms)


def backoff_ms(attempt, base_ms, cap_ms, retry_after=None, now=None):
    if isinstance(attempt, bool) or not isinstance(attempt, int) or attempt < 0:
        raise ValueError('attempt must be a nonnegative integer')
    for name, v in (('base_ms', base_ms), ('cap_ms', cap_ms)):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError(f'{name} must be a positive finite number')
        if not math.isfinite(v) or v <= 0:
            raise ValueError(f'{name} must be a positive finite number')
    client = min(cap_ms, base_ms * (2 ** attempt))
    server = parse_retry_after(retry_after, now)
    if server is not None:
        return max(client, server)
    return client


def eligible(status, method, idempotency_key, policy):
    retry = policy.get('retry', {}) if isinstance(policy, dict) else {}
    if status not in retry.get('statuses', []):
        return False
    safe_methods = retry.get('safe_methods', [])
    m = (method or '').upper() if isinstance(method, str) else ''
    if m and m in safe_methods:
        return True
    keyed_methods = retry.get('keyed_methods', [])
    return method in keyed_methods and bool(idempotency_key)
