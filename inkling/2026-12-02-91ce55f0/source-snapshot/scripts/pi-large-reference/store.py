class ReceiptStore:
    def __init__(self):self._expires={}
    def seen(self,tenant,event_id,now_ms):
        key=(tenant,event_id);expiry=self._expires.get(key)
        if expiry is None:return False
        if now_ms>=expiry:del self._expires[key];return False
        return True
    def mark(self,tenant,event_id,now_ms,ttl_ms):
        if ttl_ms<=0:raise ValueError('ttl')
        self._expires[(tenant,event_id)]=now_ms+ttl_ms
