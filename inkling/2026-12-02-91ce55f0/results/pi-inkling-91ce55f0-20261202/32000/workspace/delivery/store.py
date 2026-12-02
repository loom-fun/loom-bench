"""In-memory receipt deduplication."""
import math


class ReceiptStore:
    def __init__(self):
        self._expires = {}

    def seen(self, tenant, event_id, now_ms):
        expires_ms = self._expires.get((tenant, event_id))
        return expires_ms is not None and now_ms < expires_ms

    def mark(self, tenant, event_id, now_ms, ttl_ms):
        if isinstance(ttl_ms, bool) or not isinstance(ttl_ms, (int, float)):
            raise ValueError('ttl_ms must be a number')
        if not math.isfinite(ttl_ms) or ttl_ms <= 0:
            raise ValueError('ttl_ms must be positive')
        self._expires[(tenant, event_id)] = now_ms + ttl_ms
