"""Same-origin intent checks for the LAN prototype's permanent deletion."""
from fastapi import HTTPException, Request


def require_delete_intent(request: Request) -> None:
    # Every LAN client may delete. These headers only protect the browser flow
    # against unintended cross-origin requests and do not identify an operator.
    if (request.headers.get('origin') != str(request.base_url).rstrip('/')
            or request.headers.get('sec-fetch-site', 'same-origin') != 'same-origin'
            or request.headers.get('x-ocr-action') != 'permanent-delete'):
        raise HTTPException(403, detail='Yêu cầu xóa phải gửi từ giao diện cùng nguồn.')
