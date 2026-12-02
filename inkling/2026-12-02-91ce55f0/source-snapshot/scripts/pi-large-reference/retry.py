import math
from datetime import datetime,timezone
from email.utils import parsedate_to_datetime
def parse_retry_after(value,now=None):
    if value is None:return None
    try:
        sec=float(value)
        return math.ceil(max(0,sec)*1000) if math.isfinite(sec) else None
    except (ValueError,TypeError,OverflowError):
        try:
            dt=parsedate_to_datetime(value);now=now or datetime.now(timezone.utc)
            return math.ceil(max(0,(dt-now).total_seconds())*1000)
        except (ValueError,TypeError,OverflowError):return None
def backoff_ms(attempt,base_ms,cap_ms,retry_after=None,now=None):
    if type(attempt) is not int or attempt<0:raise ValueError('attempt')
    for value in [base_ms,cap_ms]:
        if not isinstance(value,(int,float)) or not math.isfinite(value) or value<=0:raise ValueError('limits')
    delay=min(cap_ms,base_ms*2**attempt);server=parse_retry_after(retry_after,now)
    return max(delay,server) if server is not None else delay
def eligible(status,method,idempotency_key,policy):
    r=policy['retry'];method=method.upper()
    return status in r['statuses'] and (method in r['safe_methods'] or (method in r['keyed_methods'] and bool(idempotency_key)))
