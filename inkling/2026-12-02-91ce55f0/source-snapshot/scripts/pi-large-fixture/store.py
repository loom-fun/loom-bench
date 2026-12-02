"""In-memory receipt deduplication."""
class ReceiptStore:
    def __init__(self): self._expires = {}
    def seen(self,tenant,event_id,now_ms):
        return event_id in self._expires
    def mark(self,tenant,event_id,now_ms,ttl_ms):
        self._expires[event_id] = now_ms + ttl_ms/1000
