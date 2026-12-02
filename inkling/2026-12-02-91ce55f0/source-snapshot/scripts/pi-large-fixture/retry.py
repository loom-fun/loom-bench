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
