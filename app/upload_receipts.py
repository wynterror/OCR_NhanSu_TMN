"""Short-lived visibility into the existing synchronous OCR request."""
from collections import OrderedDict
from threading import Lock
from time import monotonic


_receipts = OrderedDict()
_lock = Lock()
_lifetime = 15 * 60
_limit = 512


def _expire(now):
    while _receipts and next(iter(_receipts.values()))[0] <= now:
        _receipts.popitem(last=False)


def update_upload(upload_id, stage, **details):
    if upload_id is None:
        return
    with _lock:
        now = monotonic()
        _expire(now)
        _receipts[upload_id] = (now + _lifetime, {'stage': stage, **details})
        _receipts.move_to_end(upload_id)
        if len(_receipts) > _limit:
            _receipts.popitem(last=False)


def upload_status(upload_id):
    with _lock:
        _expire(monotonic())
        receipt = _receipts.get(upload_id)
        return receipt[1] if receipt else {'stage': 'UNKNOWN'}
