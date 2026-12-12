"""Re-read missing fields from the stored original: preview, selective apply, review.

Rules (v0.6.10):
- A preview never writes. It proposes values only for fields that are empty now,
  never for the name, title or grade.
- Applying needs the record version the preview was based on (optimistic
  concurrency) and only touches fields that are still empty.
- A record that is not yet approved (REVIEW, never exported) receives the values
  in its business fields, marked "chưa kiểm tra" until the record is approved.
- A record that is approved, auto-accepted (SUCCESS) or exported keeps the values
  PENDING in its evidence JSON: business fields, Excel, copy rows and export
  snapshots never see them until a reviewer confirms each one.
- Every apply, confirm, discard and supersede is written to document_field_events.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from app.db import DocumentFieldEvent

PROPOSABLE = ('ngay_gia_nhap', 'ngay_sinh', 'chuyen_nganh', 'kinh_nghiem', 'cong_trinh_hien_tai',
              'ngay_bat_dau_cong_tac', 'so_dien_thoai')
LABELS = {'ngay_gia_nhap': 'Ngày gia nhập', 'ngay_sinh': 'Ngày sinh', 'chuyen_nganh': 'Chuyên ngành',
          'kinh_nghiem': 'Kinh nghiệm', 'cong_trinh_hien_tai': 'Công tác tại',
          'ngay_bat_dau_cong_tac': 'Ngày bắt đầu công tác', 'so_dien_thoai': 'Số điện thoại'}
LIMITS = {'chuyen_nganh': 250, 'kinh_nghiem': 100, 'cong_trinh_hien_tai': 1500, 'so_dien_thoai': 40}
CONFIDENCE = {'HIGH': 'Khớp 3 lượt đọc độc lập', 'FORMAT': 'Đọc theo nhãn, đúng định dạng',
              'REVIEW': 'Cần đối chiếu ảnh gốc'}
SOURCE = 'reread_preview'


class SupplementError(ValueError):
    """Invalid supplement request (HTTP 422)."""


class SupplementConflict(SupplementError):
    """The record no longer matches what the reviewer saw (HTTP 409)."""


def is_empty(value):
    return value is None or (isinstance(value, str) and not value.strip())


def mode_for(record):
    """'pending' once a record counts as accepted or has left in an export."""
    return 'pending' if record.status in ('SUCCESS', 'VERIFIED') or record.exported_at is not None else 'direct'


def state(record):
    data = (record.ocr_json or {}).get('supplements') or {}
    return {'pending': dict(data.get('pending') or {}), 'applied': dict(data.get('applied') or {})}


def _store(record, data):
    # Reassign the whole JSON so the change is persisted (JSONB is not mutation-tracked).
    record.ocr_json = {**(record.ocr_json or {}), 'supplements': data}


def _value_text(value):
    return value.isoformat() if isinstance(value, date) else value


def confidence_of(employee_information, field):
    review = (employee_information.get('field_review') or {}).get(field)
    evidence = ((employee_information.get('profile') or {}).get('fields') or {}).get(field) or {}
    if review:
        return 'REVIEW'
    if evidence.get('agreed') is True:
        return 'HIGH'
    if evidence.get('agreed') is False:
        return 'REVIEW'
    return 'FORMAT'


def build_proposals(record, result):
    """Proposals for currently empty fields; plus which empty fields had no evidence."""
    information = (result.ocr_json or {}).get('employee_information') or {}
    profile = ((information.get('profile') or {}).get('fields') or {})
    pending = state(record)['pending']
    proposals, absent = [], []
    for field in PROPOSABLE:
        if not is_empty(_value_text(getattr(record, field))) or field in pending:
            continue
        value = result.fields.get(field)
        if is_empty(value):
            absent.append({'field': field, 'label': LABELS[field]})
            continue
        evidence = profile.get(field) or {}
        reads = evidence.get('reads') or {}
        level = confidence_of(information, field)
        proposals.append({
            'field': field, 'label': LABELS[field], 'current': None, 'proposed': value,
            'confidence': level, 'confidence_label': CONFIDENCE[level],
            'method': evidence.get('method') or ('label' if field == 'ngay_gia_nhap' else 'ocr'),
            'evidence_text': reads.get('general') if isinstance(reads, dict) else None,
            'warnings': [w for w in result.warnings if LABELS[field].lower() in w.lower()],
        })
    return proposals, absent


def _validate(field, value):
    if field not in PROPOSABLE:
        raise SupplementError('Trường không được phép bổ sung bằng đọc lại.')
    if not isinstance(value, str) or is_empty(value):
        raise SupplementError('Giá trị bổ sung không được để trống.')
    value = value.strip()
    if '@' in value:
        raise SupplementError('Không hỗ trợ Email trong các trường nghiệp vụ.')
    if field.startswith('ngay_'):
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise SupplementError('Ngày phải có định dạng YYYY-MM-DD hợp lệ.') from exc
    elif len(value) > LIMITS[field]:
        raise SupplementError('Trường dữ liệu quá dài.')
    return value


def _event(session, record, action, field, previous, current, detail=None):
    session.add(DocumentFieldEvent(document_id=record.id, action=action, field=field,
                                   previous=previous, current=current, detail=detail or {}, actor_id=None))


def apply(session, record, values, meta=None):
    """Apply selected proposals. Returns the mode used. Raises SupplementError."""
    if not values:
        raise SupplementError('Chưa chọn trường nào để áp dụng.')
    meta = meta or {}
    mode = mode_for(record)
    data = state(record)
    now = datetime.now(timezone.utc).isoformat()
    cleaned = {}
    for field, value in values.items():
        cleaned[field] = _validate(field, value)
        if not is_empty(_value_text(getattr(record, field))) or field in data['pending']:
            # Never overwrite a value a person entered or already has pending.
            raise SupplementConflict(f'{LABELS[field]} đã có giá trị. Đọc lại để có đề xuất mới.')
    for field, value in cleaned.items():
        info = meta.get(field) or {}
        level = info.get('confidence') if info.get('confidence') in CONFIDENCE else 'REVIEW'
        detail = {'source': SOURCE, 'confidence': level, 'mode': mode}
        if mode == 'pending':
            data['pending'][field] = {'value': value, 'proposed_at': now, 'confidence': level, 'source': SOURCE}
            _event(session, record, 'supplement_pending', field, None, value, detail)
        else:
            setattr(record, field, date.fromisoformat(value) if field.startswith('ngay_') else value)
            data['applied'][field] = {'value': value, 'applied_at': now, 'confidence': level, 'source': SOURCE}
            _event(session, record, 'supplement_applied', field, None, value, detail)
    _store(record, data)
    return mode


def review(session, record, confirm=(), discard=()):
    """Confirm (write to the business field) or discard pending supplements."""
    data = state(record)
    confirm, discard = list(dict.fromkeys(confirm)), list(dict.fromkeys(discard))
    if not confirm and not discard:
        raise SupplementError('Chưa chọn trường bổ sung nào.')
    if set(confirm) & set(discard):
        raise SupplementError('Một trường không thể vừa xác nhận vừa bỏ.')
    for field in confirm + discard:
        if field not in data['pending']:
            raise SupplementConflict('Không có bổ sung chờ kiểm tra cho trường này. Tải lại hồ sơ.')
    for field in confirm:
        if not is_empty(_value_text(getattr(record, field))):
            raise SupplementConflict(f'{LABELS[field]} đã có giá trị; không ghi đè. Hãy bỏ bổ sung này.')
    for field in confirm:
        item = data['pending'].pop(field)
        setattr(record, field, date.fromisoformat(item['value']) if field.startswith('ngay_') else item['value'])
        _event(session, record, 'supplement_confirmed', field, None, item['value'], {'source': item.get('source', SOURCE)})
    for field in discard:
        item = data['pending'].pop(field)
        _event(session, record, 'supplement_discarded', field, item['value'], None, {'reason': 'reviewer'})
    _store(record, data)


def after_edit(session, record, changed, verified):
    """Keep markers honest after a normal edit: a typed value supersedes a pending
    supplement; approval clears the "chưa kiểm tra" markers of applied values."""
    data = state(record)
    touched = False
    for field in list(data['pending']):
        if field in changed and not is_empty(_value_text(getattr(record, field))):
            item = data['pending'].pop(field)
            _event(session, record, 'supplement_superseded', field, item['value'], _value_text(getattr(record, field)),
                   {'reason': 'manual_edit'})
            touched = True
    for field in list(data['applied']):
        if verified or (field in changed and _value_text(getattr(record, field)) != data['applied'][field]['value']):
            data['applied'].pop(field)
            touched = True
    if touched:
        _store(record, data)


def history(session, document_id):
    from sqlalchemy import desc, select
    events = session.scalars(select(DocumentFieldEvent).where(DocumentFieldEvent.document_id == document_id)
                             .order_by(desc(DocumentFieldEvent.created_at), DocumentFieldEvent.id).limit(200)).all()
    return [{'action': e.action, 'field': e.field, 'previous': e.previous, 'current': e.current,
             'detail': e.detail, 'actor_id': None, 'created_at': e.created_at.isoformat()} for e in events]
