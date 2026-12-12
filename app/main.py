"""OCR Decision MVP — PostgreSQL + local image storage.

Run: uvicorn app.main:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import hashlib
import os
import uuid
from threading import BoundedSemaphore, Lock
from types import SimpleNamespace
from typing import Literal

from fastapi import FastAPI, HTTPException, UploadFile, File, Query, Request, Depends, Header
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, desc, func, not_, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import defer, undefer

from app.db import Document, DocumentLifecycleEvent, DocumentGradeEvent, ExportBatch, SessionLocal, engine, history_filters, init_db
from app.permanent_delete import MAX_BATCH_SIZE, lock_image, router as permanent_delete_router
from app.appointment_extractor import LEGACY_NUMBER_WARNING, LEGACY_SIGNING_WARNING, REQUIRED as APPOINTMENT_REQUIRED, signing_region
from app.employee_grade import GRADE_CODES, GRADE_FIELDS, current_grade, update_grade, classify_employee_grade, ocr_title_evidence
from app.excel import EXPORT_REASONS, WORKSPACE_FORMAT, build_workspace_xlsx, export_summary
from app.document_classifier import APPOINTMENT, CLASSIFIER_VERSION, CONCURRENT, NEW_EMPLOYEE, SUPPORTED_TYPES, TRANSFER
from app.concurrent_extractor import EMAIL_SHAPE, REQUIRED as CONCURRENT_REQUIRED
from app.document_processing import process_ocr_result, FIELDS_BY_TYPE, TRANSFER_FIELDS as FIELDS, TRANSFER_REQUIRED
from app.ocr import available_languages, ocr_image_details as ocr_image
from app.parser import redact_email
from app.storage import InvalidImage, MAX_UPLOAD_BYTES, STORAGE_ROOT, get_original_path, store_original, validate_image
from app.upload_receipts import update_upload, upload_status
from app import supplements

ROOT = Path(__file__).resolve().parent.parent
ASSET_VERSION = sha256(b''.join((ROOT / 'static' / name).read_bytes() for name in ('app.js', 'style.css'))).hexdigest()[:16]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    from app.ocr_runtime import certified_runtime
    certified_runtime()  # Docker rejects unbenchmarked runtime/model drift.
    # PostgreSQL is required: fail fast rather than silently falling back to SQLite.
    init_db()
    yield


app = FastAPI(title='OCR Workspace', version='0.6.10', lifespan=lifespan)
app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')
app.include_router(permanent_delete_router)


VN_TIME = timezone(timedelta(hours=7))  # file names only
OCR_FAILED_WARNING = 'Nhận diện thất bại; ảnh gốc đã được lưu. Tải lại đúng ảnh này để thử OCR lại.'
APPOINTMENT_COLUMNS = ('chuc_vu_cu', 'chuc_vu_moi', 'ngay_ky', 'ngay_hieu_luc')
CONCURRENT_COLUMNS = ('chuc_vu_kiem_nhiem', 'cong_trinh_kiem_nhiem', 'email')
EMPLOYEE_PROFILE_COLUMNS = ('ngay_sinh', 'chuyen_nganh', 'kinh_nghiem', 'ngay_bat_dau_cong_tac')
OCR_SLOTS = BoundedSemaphore(2)
# Wait for a free OCR slot instead of failing after 3 s. The queue is bounded so
# a burst cannot pin every worker thread; beyond it the server answers 503.
OCR_QUEUE_WAIT_SECONDS = float(os.environ.get('OCR_QUEUE_WAIT_SECONDS', '45'))
OCR_MAX_WAITING = int(os.environ.get('OCR_MAX_WAITING', '8'))
_ocr_waiting = 0
_ocr_waiting_lock = Lock()


def acquire_ocr_slot(upload_id):
    global _ocr_waiting
    if OCR_SLOTS.acquire(blocking=False):
        return
    with _ocr_waiting_lock:
        if _ocr_waiting >= OCR_MAX_WAITING:
            raise HTTPException(503, detail='OCR đang bận. Vui lòng thử lại sau.')
        _ocr_waiting += 1
    update_upload(upload_id, 'QUEUED')
    try:
        acquired = OCR_SLOTS.acquire(timeout=OCR_QUEUE_WAIT_SECONDS)
    finally:
        with _ocr_waiting_lock:
            _ocr_waiting -= 1
    if not acquired:
        raise HTTPException(503, detail='OCR đang bận quá lâu. Vui lòng thử lại sau.')


# History rows omit OCR text and evidence: the UI loads them per record from
# /api/documents/{id}. These columns are also deferred in the list query.
LIST_OMITTED = ('raw_text', 'article1_text', 'employee_information', 'processing_metrics')


def as_record(d: Document, *, light: bool = False) -> dict:
    classification = d.classification_json or {}
    known = (d.document_type in SUPPORTED_TYPES and d.classification_status == 'CONFIRMED'
             and classification.get('document_type', d.document_type) == d.document_type)
    field_names = FIELDS_BY_TYPE.get(d.document_type, ()) if known else ()
    # The email field is the one place an address is shown; others stay redacted.
    fields = {k: (getattr(d, k).isoformat() if isinstance(getattr(d,k),date)
              else (getattr(d, k) or None) if k == 'email'
              else redact_email(getattr(d,k) or '') or None) for k in field_names}
    employee = d.document_type == NEW_EMPLOYEE
    grade = current_grade(d) if employee else {}
    grade_pending = employee and grade.get('grade_status') != 'CONFIRMED'
    evidence = 'VERIFIED' if d.status == 'VERIFIED' else ocr_title_evidence(d.ocr_json)
    source_fields = (d.ocr_json or {}).get('fields') or {}
    if 'chuc_vu' in source_fields and (source_fields['chuc_vu'] or '') != d.chuc_vu:
        evidence = 'USER_REVIEWED'
    suggestion = (dict(classify_employee_grade(fields.get('chuc_vu'), evidence),
                       title_review_required=(evidence == 'REVIEW' or not known)) if employee else None)
    record = {
        'id': str(d.id), 'filename': d.filename, 'status': d.status,
        'document_id': str(d.id), 'document_type': d.document_type,
        'classification_status': d.classification_status,
        'classification': d.classification_json or {}, 'ocr_status': d.status,
        'extraction_status': d.status if known else 'NOT_RUN',
        'persistence_status': 'SAVED',
        'revocation_status': 'REVOKED' if d.revoked_at else 'ACTIVE',
        'workflow_status': 'CLASSIFICATION_REVIEW' if not known else 'GRADE_REVIEW' if grade_pending else 'OCR_REVIEW' if d.status not in ('SUCCESS','VERIFIED') else 'SAVED',
        'review_required': not known or d.status not in ('SUCCESS','VERIFIED') or grade_pending,
        **grade,
        'grade_suggestion': suggestion,
        'extracted_data': fields,
        'warnings': [warning for warning in (d.warnings or [])
                     if d.document_type != APPOINTMENT or warning not in (LEGACY_NUMBER_WARNING, LEGACY_SIGNING_WARNING)],
        'confidence': d.ocr_confidence,
        'created_at': d.created_at.isoformat() if d.created_at else None,
        'revoked_at': d.revoked_at.isoformat() if d.revoked_at else None,
        'revoked_reason': d.revoked_reason, 'revoked_by': d.revoked_by,
        'image_url': f'/api/documents/{d.id}/image',
        'size_bytes': d.size_bytes,
        'information_box_url': f'/api/documents/{d.id}/information-box' if d.document_type == NEW_EMPLOYEE else None,
        # Kiêm nhiệm: which fields the reviewer should compare with the original.
        'field_review': (d.ocr_json or {}).get('field_review') if d.document_type == CONCURRENT else None,
        'exported_at': d.exported_at.isoformat() if d.exported_at else None,
        # Re-read supplements: 'pending' values are NOT in the business fields (never exported
        # or copied) until confirmed; 'applied' marks values written to a not-yet-approved record.
        'supplements': supplements.state(d) if employee else None,
        # Optimistic concurrency token for edits, and "OCR engine failed" marker.
        'updated_at': d.updated_at.isoformat() if d.updated_at else None,
        'ocr_failed': bool((d.ocr_json or {}).get('ocr_failed')),
        'export_batch_id': str(d.export_batch_id) if d.export_batch_id else None,
        **fields,
    }
    if not light:
        record.update(
            processing_metrics=d.processing_metrics or {},
            raw_text=redact_email(d.raw_text), article1_text=redact_email(d.article1_text),
            employee_information=({**{k:v for k,v in (d.ocr_json or {}).get('employee_information',{}).items() if k in ('region','field_review','version','field_evidence','field_boxes')},
                                   # Given names seen in the biography text: reviewer hint only, never a field value.
                                   'name_mentions': (((d.ocr_json or {}).get('employee_information') or {}).get('profile') or {}).get('name_mentions') or []}
                                  if employee else None))
    return record


@app.get('/')
def homepage():
    html = (ROOT / 'static' / 'index.html').read_text(encoding='utf-8')
    # Hash both assets as one release, revalidate the HTML shell on every visit.
    html = html.replace('/static/style.css', '/static/style.css?v=' + ASSET_VERSION)
    html = html.replace('/static/app.js', '/static/app.js?v=' + ASSET_VERSION)
    return Response(html, media_type='text/html', headers={'Cache-Control':'no-store', 'X-OCR-Assets':ASSET_VERSION})


@app.get('/api/health')
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text('SELECT 1'))
    except Exception:
        raise HTTPException(503, detail='PostgreSQL chưa kết nối được. Kiểm tra Docker và DATABASE_URL.')
    langs = available_languages()
    from app.ocr_runtime import certified_runtime
    runtime=certified_runtime()
    return {'database': 'postgresql:ok', 'ocr': ('ready' if 'vie' in langs else 'missing_vie'), 'version': app.version,
        'ocr_runtime':{'verified':runtime['verified'],'fingerprint':runtime['fingerprint']}}


def recognize(raw, *, manual_type=None, upload_id=None):
    # Bound concurrent OCR/RAM without holding a database connection or lock.
    acquire_ocr_slot(upload_id)
    try:
        try:
            image, mime, extension = validate_image(raw)
        except InvalidImage as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        with image:
            update_upload(upload_id, 'PROCESSING')
            engine_failed = False
            try:
                ocr = ocr_image(image)
            except Exception:
                engine_failed = True
                ocr = SimpleNamespace(text='', confidence=None, words=[], language=None, seconds=0)
            result = process_ocr_result(ocr, image_height=image.height * getattr(ocr, 'scale', 1), manual_type=manual_type, image=image)
            if engine_failed:
                result.ocr_json['ocr_failed'] = True
                result.warnings.insert(0, OCR_FAILED_WARNING)
            if not ocr.text.strip():
                result.warnings.insert(0, 'OCR chưa đọc được nội dung. Kiểm tra ảnh gốc và Tesseract.')
                result.status = 'REVIEW'
            return ocr.confidence, result, mime, extension
    finally:
        OCR_SLOTS.release()


def apply_processing(record, result, confidence):
    previous_title = record.chuc_vu
    previous_type = record.document_type
    record.document_type = result.classification.document_type
    record.classification_status = result.classification.classification_status
    record.classification_json = result.classification.to_dict()
    record.processing_metrics = result.metrics
    record.raw_text, record.article1_text = result.raw_text, result.article1_text
    record.status, record.warnings, record.ocr_json = result.status, result.warnings, result.ocr_json
    record.ocr_confidence = int(round(confidence)) if confidence is not None else None
    for key in (*FIELDS, 'ngay_gia_nhap'):
        value = result.fields.get(key)
        setattr(record, key, date.fromisoformat(value) if key.startswith('ngay_') and value else
                None if key.startswith('ngay_') else value or '')
    for key in APPOINTMENT_COLUMNS:
        value = result.fields.get(key)
        setattr(record, key, date.fromisoformat(value) if key.startswith('ngay_') and value else value)
    for key in CONCURRENT_COLUMNS:
        setattr(record, key, result.fields.get(key) or None)
    for key in EMPLOYEE_PROFILE_COLUMNS:
        value = result.fields.get(key)
        setattr(record, key, (date.fromisoformat(value) if value else None) if key.startswith('ngay_') else value or None)
    if previous_type in (APPOINTMENT, CONCURRENT) or record.document_type in (APPOINTMENT, CONCURRENT):
        for key in GRADE_FIELDS:
            setattr(record, key, None)
    if record.document_type == APPOINTMENT:
        record.cap_bac = result.fields.get('cap_bac')
    if record.document_type == NEW_EMPLOYEE:
        update_grade(record, previous_title=previous_title, evidence=ocr_title_evidence(result.ocr_json))


async def read_upload(file):
    try:
        raw = await file.read(MAX_UPLOAD_BYTES + 1)
    finally:
        await file.close()
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(422, detail='Ảnh rỗng hoặc vượt quá 15 MB.')
    return raw


@app.get('/api/uploads/{upload_id}')
def get_upload_status(upload_id: uuid.UUID, response: Response):
    response.headers['Cache-Control'] = 'private, no-store'
    return upload_status(upload_id)


@app.post('/api/uploads/lookup')
async def lookup_saved_upload(response: Response, file: UploadFile = File(...)):
    # Recover a committed record after a lost response or an app restart.
    # This route does not decode, OCR, store or reactivate an image.
    digest = sha256(await read_upload(file)).hexdigest()
    response.headers['Cache-Control'] = 'private, no-store'
    with SessionLocal() as session:
        existing = session.scalar(select(Document.id).where(Document.sha256 == digest))
        return {'document_id': str(existing) if existing else None}


@app.post('/api/documents', status_code=201)
async def upload_document(file: UploadFile = File(...), x_ocr_upload_id: uuid.UUID | None = Header(None)):
    update_upload(x_ocr_upload_id, 'UPLOADED')
    try:
        raw = await read_upload(file)
        digest = sha256(raw).hexdigest()
        with SessionLocal() as session:
            existing = session.scalar(select(Document).where(Document.sha256 == digest))
            result = {'duplicate': True, 'document': as_record(existing)} if existing else None
            retry_unknown = bool(existing and unknown_draft(existing))
            stamp = existing.updated_at if existing else None
        if retry_unknown:
            # The user uploaded the same original again: re-read THIS record only.
            result = await run_in_threadpool(reclassify_duplicate, result, stamp, raw, x_ocr_upload_id)
        if result is None:
            conf, parsed, mime, extension = await run_in_threadpool(recognize, raw, upload_id=x_ocr_upload_id)
            filename = Path(file.filename or 'clipboard.png').name[:250]
            result = await run_in_threadpool(save_upload, raw, extension, digest, filename, mime, parsed, conf)
        update_upload(x_ocr_upload_id, 'SAVED', document_id=result['document']['id'], duplicate=result['duplicate'])
        return result
    except Exception as error:
        update_upload(x_ocr_upload_id, 'FAILED', detail=error.detail if isinstance(error, HTTPException) else None)
        raise


def unknown_draft(record):
    # Only drafts classified by an older classifier: a retry after a lost response
    # for a record the current classifier already judged must not OCR again.
    if record.revoked_at is not None or record.status == 'VERIFIED':
        return False
    if (record.ocr_json or {}).get('ocr_failed'):
        return True  # the engine failed on this original: a re-upload retries OCR
    return ((record.document_type not in SUPPORTED_TYPES or record.classification_status != 'CONFIRMED')
            and (record.classification_json or {}).get('version') != CLASSIFIER_VERSION)


def reclassify_duplicate(result, stamp, raw, upload_id):
    """Re-OCR an unclassified draft when its exact original is uploaded again.

    Records saved before a new document type existed (e.g. Kiêm nhiệm before
    v0.6.0) stay UNKNOWN; a duplicate upload used to return them unchanged. Only
    the uploaded record is touched, its ID/SHA/original are kept, and it is
    updated only when the current classifier confirms a supported type.
    """
    doc_id = uuid.UUID(result['document']['id'])
    try:
        confidence, parsed, _, _ = recognize(raw, upload_id=upload_id)
    except HTTPException as error:
        if error.status_code != 503:
            raise
        return {**result, 'reclassified': False, 'reclassify_skipped': 'ocr_busy'}
    retried_failure = bool(result['document'].get('ocr_failed')) and not parsed.ocr_json.get('ocr_failed')
    if not retried_failure and (parsed.classification.document_type not in SUPPORTED_TYPES
            or parsed.classification.classification_status != 'CONFIRMED'):
        return {**result, 'reclassified': False}
    with SessionLocal() as session:
        record = session.scalar(select(Document).where(Document.id == doc_id).with_for_update())
        if not record or record.updated_at != stamp or not unknown_draft(record):
            return {'duplicate': True, 'reclassified': False, 'document': as_record(record)} if record else result
        employee_before = record.document_type == NEW_EMPLOYEE
        previous_grade = {**current_grade(record), 'chuc_vu': record.chuc_vu} if employee_before else {}
        apply_processing(record, parsed, confidence)
        record.classification_json = {**record.classification_json, 'trigger':
                                      'ocr_retry_after_failure' if retried_failure else 'duplicate_upload_reclassification'}
        updated_grade = {**current_grade(record), 'chuc_vu': record.chuc_vu} if record.document_type == NEW_EMPLOYEE else {}
        if previous_grade != updated_grade:
            session.add(DocumentGradeEvent(document_id=record.id, previous=previous_grade, current=updated_grade, actor_id=None))
        session.commit()
        session.refresh(record)
        return {'duplicate': True, 'reclassified': True, 'document': as_record(record)}


def save_upload(raw, extension, digest, filename, mime, parsed, confidence):
    # Retain the original on DB/response errors: commit can succeed before
    # refresh fails, or its acknowledgement can be lost. Retry by SHA-256 can
    # recover the record; unreferenced files can be reconciled separately.
    try:
        with SessionLocal() as session:
            lock_image(session, digest)
            existing = session.scalar(select(Document).where(Document.sha256 == digest))
            if existing:
                return {'duplicate': True, 'document': as_record(existing)}
            relative, _, _ = store_original(raw, extension)
            record = Document(sha256=digest, filename=filename, image_path=relative,
                              content_type=mime, size_bytes=len(raw))
            apply_processing(record, parsed, confidence)
            session.add(record)
            session.commit()
            session.refresh(record)
            return {'duplicate': False, 'document': as_record(record)}
    except IntegrityError:
        # Simultaneous uploads with identical SHA-256: return the winner.
        with SessionLocal() as session:
            winner = session.scalar(select(Document).where(Document.sha256 == digest))
            if winner:
                return {'duplicate': True, 'document': as_record(winner)}
        raise HTTPException(409, detail='Xung đột khi lưu ảnh trùng.')


def export_ready_condition():
    """SQL mirror of app.excel.export_exclusion() for non-revoked rows.

    Every compared column is COALESCEd: a NULL comparison would make the whole
    expression NULL and silently drop the row from the "needs review" filter.
    """
    text_value = lambda column: func.coalesce(column, '')
    appointment_complete = and_(text_value(Document.cap_bac).in_(GRADE_CODES), *(
        getattr(Document, key).is_not(None) if key.startswith('ngay_') else text_value(getattr(Document, key)) != ''
        for key in APPOINTMENT_REQUIRED if key != 'cap_bac'))
    return and_(
        text_value(Document.classification_status) == 'CONFIRMED',
        text_value(Document.document_type).in_(SUPPORTED_TYPES),
        text_value(Document.status).in_(['SUCCESS', 'VERIFIED']),
        or_(text_value(Document.document_type) != NEW_EMPLOYEE,
            and_(text_value(Document.grade_status) == 'CONFIRMED', text_value(Document.cap_bac).in_(GRADE_CODES))),
        or_(text_value(Document.document_type) != APPOINTMENT, appointment_complete),
        or_(text_value(Document.document_type) != CONCURRENT, and_(*(
            getattr(Document, key).is_not(None) if key.startswith('ngay_') else text_value(getattr(Document, key)) != ''
            for key in CONCURRENT_REQUIRED))))


@app.get('/api/documents')
def list_documents(response: Response, q: str = '', limit: int = Query(200, ge=1, le=1000),
                   state: Literal['active', 'revoked', 'all'] = 'active',
                   document_type: Literal['TRANSFER_DECISION', 'NEW_EMPLOYEE', 'UNKNOWN', 'APPOINTMENT_DECISION', 'CONCURRENT_APPOINTMENT_DECISION'] | None = None,
                   offset: int = Query(0, ge=0), review: bool = False):
    with SessionLocal() as session:
        # Pending = active and not yet exportable, counted per type for the UI
        # (independent of the type tab, so every tab can show its badge).
        pending = and_(Document.revoked_at.is_(None), not_(export_ready_condition()))
        # document_type is NOT NULL, so group on the plain column (a COALESCE
        # with bound literals differs between SELECT and GROUP BY in PostgreSQL).
        pending_counts = dict(session.execute(
            select(Document.document_type, func.count())
            .where(*history_filters(None, q), pending).group_by(Document.document_type)).all())
        conditions = history_filters(document_type, q)
        if review:
            conditions.append(pending)
        active_count = session.scalar(select(func.count()).select_from(Document).where(*conditions, Document.revoked_at.is_(None)))
        if state != 'all':
            conditions.append(Document.revoked_at.is_(None) if state == 'active' else Document.revoked_at.is_not(None))
        total = session.scalar(select(func.count()).select_from(Document).where(*conditions))
        query = (select(Document).options(defer(Document.raw_text), defer(Document.article1_text))
                 .where(*conditions).order_by(desc(Document.created_at), Document.id).limit(limit).offset(offset))
        documents = [as_record(x, light=True) for x in session.scalars(query).all()]
    response.headers['Cache-Control'] = 'private, no-store'
    return {'documents': documents, 'total': total, 'active_count': active_count,
            'pending_counts': pending_counts, 'pending_total': sum(pending_counts.values()),
            'permissions': {'permanent_delete': True, 'permanent_delete_batch_limit': MAX_BATCH_SIZE}}


@app.get('/api/statistics')
def statistics():
    with SessionLocal() as session:
        rows = session.execute(select(Document.document_type, Document.revoked_at.is_not(None), func.count()).group_by(Document.document_type, Document.revoked_at.is_not(None))).all()
    return {'scope': 'all_stored_documents', 'total': sum(n for _, _, n in rows),
            'transfer': sum(n for t, _, n in rows if t == TRANSFER),
            'new_employee': sum(n for t, _, n in rows if t == NEW_EMPLOYEE),
            'appointment': sum(n for t, _, n in rows if t == APPOINTMENT),
            'concurrent': sum(n for t, _, n in rows if t == CONCURRENT),
            'revoked': sum(n for _, revoked, n in rows if revoked)}


def lifecycle_history(session, document_id):
    events = session.scalars(select(DocumentLifecycleEvent).where(
        DocumentLifecycleEvent.document_id == document_id
    ).order_by(desc(DocumentLifecycleEvent.created_at), DocumentLifecycleEvent.id).limit(100)).all()
    return [{'action': event.action, 'reason': event.reason, 'actor_id': event.actor_id,
             'created_at': event.created_at.isoformat()} for event in events]


def grade_history(session, document_id):
    events = session.scalars(select(DocumentGradeEvent).where(DocumentGradeEvent.document_id == document_id)
        .order_by(desc(DocumentGradeEvent.created_at), DocumentGradeEvent.id).limit(100)).all()
    return [{'previous': event.previous, 'current': event.current, 'actor_id': None,
             'created_at': event.created_at.isoformat()} for event in events]


@app.get('/api/documents/{doc_id}')
def get_document(doc_id: uuid.UUID):
    with SessionLocal() as session:
        record = session.get(Document, doc_id)
        if not record:
            raise HTTPException(404, detail='Không tìm thấy Quyết định.')
        return {'document': {**as_record(record), 'lifecycle_history': lifecycle_history(session, record.id),
                             'grade_history': grade_history(session, record.id),
                             'supplement_history': supplements.history(session, record.id)}}


@app.get('/api/documents/{doc_id}/image')
def get_image(doc_id: uuid.UUID):
    with SessionLocal() as session:
        record = session.get(Document, doc_id)
        if not record:
            raise HTTPException(404, detail='Không tìm thấy ảnh.')
        path = get_original_path(record.image_path)
        mime = record.content_type
    if not path.is_file():
        raise HTTPException(404, detail='Ảnh gốc không còn trong storage.')
    return FileResponse(path, media_type=mime, headers={'Cache-Control':'private, no-store', 'X-Content-Type-Options':'nosniff'})


@app.get('/api/documents/{doc_id}/information-box')
def information_box(doc_id: uuid.UUID):
    from app.employee_region import detect_employee_info_regions, EmployeeRegion
    with SessionLocal() as session:
        record=session.get(Document,doc_id)
        if not record or record.document_type != NEW_EMPLOYEE:raise HTTPException(404,detail='Không có khung thông tin nhân viên.')
        path=get_original_path(record.image_path)
        information=(record.ocr_json or {}).get('employee_information') or {}
        selected=information.get('region') or {}
    try:image,_,_=validate_image(path.read_bytes())
    except (InvalidImage,OSError):raise HTTPException(404,detail='Không đọc được ảnh gốc.')
    try:
        proposals=detect_employee_info_regions(image,yellow_fill=selected.get('detection_method')=='yellow_fill_white_border')
        matching=[r for r in proposals if list(r.bbox)==selected.get('bbox')]
        region=matching[0] if len(matching)==1 else proposals[0] if len(proposals)==1 else None
        method = selected.get('detection_method')
        if method in ('prominent_lines','prominent_role_anchor') or (region is None and (
                method == 'anchor_cluster' or (method in ('yellow_border','yellow_fill_white_border')
                                               and selected.get('is_verified') is True))):
            box=selected.get('bbox')
            if isinstance(box,(list,tuple)) and len(box)==4 and all(isinstance(v,(int,float)) for v in box):
                l,t,r,b=box
                if 0<=l<r<=image.width and 0<=t<b<=image.height and (r-l)*(b-t)<image.width*image.height*.3:
                    region=EmployeeRegion(tuple(round(v) for v in box),method,None)
        if not region:raise HTTPException(404,detail='Chưa xác định được khung. Hãy xem ảnh gốc.')
        crop=image.crop(region.bbox)
        try:
            buffer=BytesIO();crop.save(buffer,format='PNG')
            return Response(buffer.getvalue(),media_type='image/png',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})
        finally:crop.close()
    finally:image.close()


_signing_cache: dict[tuple[str, str], dict | None] = {}
_signing_cache_lock = Lock()
SIGNING_CACHE_SIZE = 64


@app.get('/api/documents/{doc_id}/signing-region')
def get_signing_region(doc_id: uuid.UUID):
    """Where the letterhead signing-date line is, for review beside "Ngày ký".

    Read-only. Records OCR'd before v0.5.7 have no stored location: the stored
    original is OCR'd once more in memory (same engine and settings) and the
    result is cached in this process only, never written to the database.
    """
    with SessionLocal() as session:
        record = session.get(Document, doc_id)
        if not record or record.document_type != APPOINTMENT:
            raise HTTPException(404, detail='Không có Quyết định Bổ nhiệm.')
        snapshot = record.ocr_json or {}
        path = get_original_path(record.image_path)
        key = (str(record.id), record.sha256)
    if 'signing_region' in snapshot:
        return {'region': snapshot['signing_region'], 'source': 'stored'}
    with _signing_cache_lock:
        if key in _signing_cache:
            return {'region': _signing_cache[key], 'source': 'located'}
    # Never queue behind uploads: the reviewer can still use the whole image.
    if not OCR_SLOTS.acquire(timeout=2):
        return {'region': None, 'source': 'busy'}
    try:
        try:
            image, _, _ = validate_image(path.read_bytes())
        except (InvalidImage, OSError):
            raise HTTPException(404, detail='Không đọc được ảnh gốc.')
        try:
            result = ocr_image(image)
            region = signing_region(result.text, result.words, scale=getattr(result, 'scale', 1),
                                    image_size=image.size)
        except Exception:
            return {'region': None, 'source': 'unavailable'}
        finally:
            image.close()
    finally:
        OCR_SLOTS.release()
    with _signing_cache_lock:
        if len(_signing_cache) >= SIGNING_CACHE_SIZE:
            _signing_cache.pop(next(iter(_signing_cache)))
        _signing_cache[key] = region
    return {'region': region, 'source': 'located'}


class GradeConfirmation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    cap_bac: Literal['1', '2A', '2B', '2C', '2D', '3A', '3B', '4A', '5', '6']
    confirm: Literal['suggestion', 'manual']


class GradePreview(BaseModel):
    model_config = ConfigDict(extra='forbid')
    chuc_vu: str

    @field_validator('chuc_vu')
    @classmethod
    def valid_title(cls, value):
        if len(value) > 250 or '@' in value:
            raise ValueError('Chức vụ không hợp lệ.')
        return value.strip()


@app.post('/api/employee-grade/suggest')
def preview_employee_grade(payload: GradePreview):
    # A user's proposed title gives only a suggestion, never confirmation.
    return classify_employee_grade(payload.chuc_vu, 'USER_REVIEWED')


def require_lifecycle_confirmation(request: Request):
    # This is a cross-site request safeguard, NOT authentication/authorization.
    # Prototype deliberately has no user identity or per-user permissions.
    origin = request.headers.get('origin')
    if (request.headers.get('x-ocr-action') != 'confirm'
            or request.headers.get('sec-fetch-site') == 'cross-site'
            or (origin and origin.rstrip('/') != str(request.base_url).rstrip('/'))):
        raise HTTPException(403, detail='Yêu cầu xác nhận phải gửi từ giao diện cùng nguồn.')


class GradeBatchItem(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: uuid.UUID
    cap_bac: Literal['1', '2A', '2B', '2C', '2D', '3A', '3B', '4A', '5', '6']


class GradeBatch(BaseModel):
    model_config = ConfigDict(extra='forbid')
    items: list[GradeBatchItem] = Field(min_length=1, max_length=100)


EMPLOYEE_REQUIRED = ('ho_ten', 'chuc_vu', 'ngay_gia_nhap')


def confirm_one_grade(item):
    # One row per transaction: a stale or incomplete row never blocks the rest.
    with SessionLocal() as session:
        record = session.scalar(select(Document).where(Document.id == item.id).with_for_update())
        if not record:
            return {'id': str(item.id), 'ok': False, 'detail': 'Không tìm thấy hồ sơ.'}
        if record.revoked_at is not None:
            return {'id': str(item.id), 'ok': False, 'detail': 'Hồ sơ đã thu hồi.'}
        if record.document_type != NEW_EMPLOYEE or record.classification_status != 'CONFIRMED':
            return {'id': str(item.id), 'ok': False, 'detail': 'Không phải hồ sơ Nhân viên mới đã xác nhận loại.'}
        if record.grade_status == 'CONFIRMED':
            return {'id': str(item.id), 'ok': False, 'detail': 'Cấp bậc đã được xác nhận trước đó.'}
        if not all(getattr(record, key) for key in EMPLOYEE_REQUIRED):
            return {'id': str(item.id), 'ok': False, 'detail': 'Thiếu họ tên, chức vụ hoặc ngày gia nhập. Mở hồ sơ để bổ sung.'}
        previous = {**current_grade(record), 'chuc_vu': record.chuc_vu}
        try:
            # Only the current title-mapping suggestion can be confirmed in bulk;
            # a changed suggestion is rejected (manual grades need the single form).
            update_grade(record, previous_title=record.chuc_vu, selected=item.cap_bac,
                         confirm='suggestion', evidence='USER_REVIEWED')
        except ValueError as exc:
            session.rollback()
            return {'id': str(item.id), 'ok': False, 'detail': str(exc)}
        session.add(DocumentGradeEvent(document_id=record.id, previous=previous,
                                       current={**current_grade(record), 'chuc_vu': record.chuc_vu}, actor_id=None))
        record.status = 'VERIFIED'
        session.commit()
        session.refresh(record)
        return {'id': str(item.id), 'ok': True, 'document': as_record(record)}


@app.post('/api/employee-grade/confirm-batch', dependencies=[Depends(require_lifecycle_confirmation)])
def confirm_grade_batch(payload: GradeBatch):
    if len({item.id for item in payload.items}) != len(payload.items):
        raise HTTPException(422, detail='Danh sách có hồ sơ trùng.')
    results = [confirm_one_grade(item) for item in payload.items]
    return {'results': results, 'confirmed': sum(r['ok'] for r in results)}


class UpdateFields(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ho_ten: str | None = ''
    chuc_vu: str | None = ''
    so_dien_thoai: str | None = ''
    cong_trinh_hien_tai: str | None = ''
    cong_trinh_dieu_chuyen: str | None = ''
    ngay_dieu_chuyen: str | None = ''
    ngay_gia_nhap: str | None = ''
    chuc_vu_cu: str | None = None
    chuc_vu_moi: str | None = None
    cap_bac: str | None = None
    ngay_ky: str | None = None
    ngay_hieu_luc: str | None = None
    chuc_vu_kiem_nhiem: str | None = None
    cong_trinh_kiem_nhiem: str | None = None
    email: str | None = None
    ngay_sinh: str | None = None
    chuyen_nganh: str | None = None
    kinh_nghiem: str | None = None
    ngay_bat_dau_cong_tac: str | None = None
    grade: GradeConfirmation | None = None
    # Not fields: the version the editor loaded, and whether this save approves.
    expected_updated_at: datetime | None = None
    verify: bool = True

    @field_validator('ho_ten', 'chuc_vu', 'so_dien_thoai', 'cong_trinh_hien_tai', 'cong_trinh_dieu_chuyen',
                     'ngay_dieu_chuyen', 'ngay_gia_nhap', *APPOINTMENT_COLUMNS, *CONCURRENT_COLUMNS, *EMPLOYEE_PROFILE_COLUMNS)
    @classmethod
    def check_length(cls, v: str | None, info):
        v = v or ''
        if info.field_name == 'email':
            v = v.strip()
            if v and (len(v) > 254 or not EMAIL_SHAPE.fullmatch(v)):
                raise ValueError('Email không đúng định dạng.')
            return v
        if '@' in v:
            raise ValueError('Không hỗ trợ Email trong các trường nghiệp vụ.')
        limits = {'ho_ten': 250, 'chuc_vu': 250, 'chuc_vu_cu': 250, 'chuc_vu_moi': 250, 'chuc_vu_kiem_nhiem': 250,
                  'so_dien_thoai': 40, 'chuyen_nganh': 250, 'kinh_nghiem': 100}
        limit = limits.get(info.field_name, 1500)
        if len(v) > limit:
            raise ValueError('Trường dữ liệu quá dài.')
        return v.strip()

    @field_validator('cap_bac')
    @classmethod
    def valid_appointment_grade(cls, value):
        grade = (value or '').strip().upper()
        if grade and grade not in GRADE_CODES:
            raise ValueError('Cấp bậc không hợp lệ.')
        return grade or None


@app.patch('/api/documents/{doc_id}')
def update_document(doc_id: uuid.UUID, changes: UpdateFields):
    with SessionLocal() as session:
        # Lock also serializes PATCH against revoke/restore in other sessions.
        record = session.scalar(select(Document).where(Document.id == doc_id).with_for_update())
        if not record:
            raise HTTPException(404, detail='Không tìm thấy Quyết định.')
        if record.revoked_at is not None:
            raise HTTPException(409, detail='Quyết định đã thu hồi. Khôi phục trước khi chỉnh sửa.')
        allowed = FIELDS_BY_TYPE.get(record.document_type, ())
        if not allowed:
            raise HTTPException(409, detail='Xác nhận loại tài liệu trước khi chỉnh sửa.')
        if changes.expected_updated_at is not None and changes.expected_updated_at != record.updated_at:
            raise HTTPException(409, detail='Hồ sơ vừa được thay đổi ở nơi khác. Đã tải bản mới nhất; thay đổi của bạn chưa được lưu.')
        control = {'expected_updated_at', 'verify'}
        if changes.model_fields_set - control - (set(allowed) | ({'grade'} if record.document_type == NEW_EMPLOYEE else set())):
            raise HTTPException(422, detail='Trường không thuộc loại tài liệu đã xác nhận.')
        # PATCH only supplied fields; omitted draft fields keep their values.
        values = {k: v for k, v in changes.model_dump(exclude_unset=True).items() if k in allowed}
        previous_status = record.status
        for key in values:
            if key.startswith('ngay_'):
                try:
                    values[key] = date.fromisoformat(values[key]) if values[key] else None
                except ValueError as exc:
                    raise HTTPException(422, detail='Ngày phải có định dạng YYYY-MM-DD hợp lệ.') from exc
        previous_title = record.chuc_vu
        previous_grade = {**current_grade(record), 'chuc_vu': previous_title}
        for k,v in values.items():
            setattr(record, k, v)
        if record.document_type == NEW_EMPLOYEE:
            confirmation = changes.grade
            title_evidence = ('USER_REVIEWED' if confirmation or previous_title != record.chuc_vu
                or record.grade_status in ('SUGGESTED','CONFIRMED') else ocr_title_evidence(record.ocr_json))
            try:
                update_grade(record, previous_title=previous_title,
                    selected=confirmation.cap_bac if confirmation else None,
                    confirm=confirmation.confirm if confirmation else None, evidence=title_evidence)
            except ValueError as exc:
                raise HTTPException(422, detail=str(exc)) from exc
            updated_grade = {**current_grade(record), 'chuc_vu': record.chuc_vu}
            if updated_grade != previous_grade:
                session.add(DocumentGradeEvent(document_id=record.id, previous=previous_grade, current=updated_grade, actor_id=None))
        required = (APPOINTMENT_REQUIRED if record.document_type == APPOINTMENT else
                    CONCURRENT_REQUIRED if record.document_type == CONCURRENT else
                    TRANSFER_REQUIRED if record.document_type == TRANSFER else
                    EMPLOYEE_REQUIRED if record.document_type == NEW_EMPLOYEE else
                    [k for k in allowed if k != 'so_dien_thoai'])
        complete = all(getattr(record, k) for k in required) and (
            record.document_type != NEW_EMPLOYEE or record.grade_status == 'CONFIRMED')
        if changes.verify:
            record.status = 'VERIFIED' if complete else 'REVIEW'
        else:
            # "Save changes" only: never approves; keeps an accepted status while complete.
            record.status = previous_status if complete and previous_status in ('SUCCESS', 'VERIFIED') else 'REVIEW'
        if record.document_type == NEW_EMPLOYEE:
            # A typed value supersedes a pending supplement; approval clears "chưa kiểm tra" markers.
            supplements.after_edit(session, record, set(values), verified=bool(changes.verify) and record.status == 'VERIFIED')
        session.commit()
        session.refresh(record)
        return {'document': {**as_record(record), 'lifecycle_history': lifecycle_history(session, record.id)}}


class SupplementApply(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_updated_at: datetime
    apply: dict[str, str]
    meta: dict[str, dict[str, str]] = {}


class SupplementReview(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_updated_at: datetime
    confirm: list[str] = []
    discard: list[str] = []


def supplement_target(session, doc_id, *, lock):
    query = select(Document).where(Document.id == doc_id)
    record = session.scalar(query.with_for_update() if lock else query)
    if not record:
        raise HTTPException(404, detail='Không tìm thấy hồ sơ.')
    if record.revoked_at is not None:
        raise HTTPException(409, detail='Hồ sơ đã thu hồi. Khôi phục trước khi bổ sung.')
    if record.document_type != NEW_EMPLOYEE or record.classification_status != 'CONFIRMED':
        raise HTTPException(409, detail='Đọc lại thông tin còn thiếu chỉ dành cho hồ sơ Nhân viên mới đã xác định loại.')
    return record


def supplement_response(session, record, **extra):
    return {'document': {**as_record(record), 'lifecycle_history': lifecycle_history(session, record.id),
                         'grade_history': grade_history(session, record.id),
                         'supplement_history': supplements.history(session, record.id)}, **extra}


@app.post('/api/documents/{doc_id}/reread-preview', dependencies=[Depends(require_lifecycle_confirmation)])
async def reread_preview(doc_id: uuid.UUID):
    """OCR the stored original again and propose values for empty fields. Writes nothing."""
    with SessionLocal() as session:
        record = supplement_target(session, doc_id, lock=False)
        path = get_original_path(record.image_path)
    if not path.is_file():
        raise HTTPException(404, detail='Không tìm thấy ảnh gốc.')
    _, result, _, _ = await run_in_threadpool(recognize, path.read_bytes(), manual_type=NEW_EMPLOYEE)
    with SessionLocal() as session:
        record = supplement_target(session, doc_id, lock=False)
        proposals, absent = supplements.build_proposals(record, result)
        return {'document_id': str(record.id), 'based_on_updated_at': record.updated_at.isoformat(),
                'mode': supplements.mode_for(record), 'proposals': proposals, 'no_evidence': absent,
                'protected_fields': ['ho_ten', 'chuc_vu', 'cap_bac'],
                'extractor_version': (result.metrics or {}).get('extractor_version'),
                'ocr_ms': (result.metrics or {}).get('total_processing_ms')}


@app.patch('/api/documents/{doc_id}/supplements', dependencies=[Depends(require_lifecycle_confirmation)])
def apply_supplements(doc_id: uuid.UUID, payload: SupplementApply):
    with SessionLocal() as session:
        record = supplement_target(session, doc_id, lock=True)
        if payload.expected_updated_at != record.updated_at:
            raise HTTPException(409, detail='Hồ sơ đã thay đổi sau khi đọc lại. Đề xuất không còn hợp lệ — hãy đọc lại.')
        try:
            mode = supplements.apply(session, record, payload.apply, payload.meta)
        except supplements.SupplementConflict as exc:
            raise HTTPException(409, detail=str(exc)) from exc
        except supplements.SupplementError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        session.commit()
        session.refresh(record)
        return supplement_response(session, record, mode=mode, applied=sorted(payload.apply))


@app.patch('/api/documents/{doc_id}/supplements/review', dependencies=[Depends(require_lifecycle_confirmation)])
def review_supplements(doc_id: uuid.UUID, payload: SupplementReview):
    with SessionLocal() as session:
        record = supplement_target(session, doc_id, lock=True)
        if payload.expected_updated_at != record.updated_at:
            raise HTTPException(409, detail='Hồ sơ vừa được thay đổi ở nơi khác. Tải lại trước khi xác nhận.')
        try:
            supplements.review(session, record, payload.confirm, payload.discard)
        except supplements.SupplementConflict as exc:
            raise HTTPException(409, detail=str(exc)) from exc
        except supplements.SupplementError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        session.commit()
        session.refresh(record)
        return supplement_response(session, record)


class RevokeRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    reason: str

    @field_validator('reason')
    @classmethod
    def validate_reason(cls, value):
        value = value.strip()
        if not value or len(value) > 2000:
            raise ValueError('Lý do thu hồi bắt buộc, tối đa 2000 ký tự.')
        return value


class RestoreRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')



def change_lifecycle(doc_id, action, reason=None):
    with SessionLocal() as session:
        record = session.scalar(select(Document).where(Document.id == doc_id).with_for_update())
        if record is None:
            raise HTTPException(404, detail='Không tìm thấy Quyết định.')
        if (record.revoked_at is not None) == (action == 'revoke'):
            raise HTTPException(409, detail='Quyết định đã thu hồi.' if action == 'revoke' else 'Quyết định đang có hiệu lực.')
        occurred_at = datetime.now(timezone.utc)
        record.revoked_at = occurred_at if action == 'revoke' else None
        record.revoked_reason = reason if action == 'revoke' else None
        record.revoked_by = None
        session.add(DocumentLifecycleEvent(document_id=record.id, action=action,
                    reason=reason, actor_id=None, created_at=occurred_at))
        # Metadata transition and audit append commit atomically. OCR status,
        # original bytes/path/SHA and OCR JSON are never modified here.
        session.commit()
        session.refresh(record)
        return {'document': {**as_record(record), 'lifecycle_history': lifecycle_history(session, record.id)}}


@app.post('/api/documents/{doc_id}/revoke', dependencies=[Depends(require_lifecycle_confirmation)])
def revoke_document(doc_id: uuid.UUID, payload: RevokeRequest):
    return change_lifecycle(doc_id, 'revoke', payload.reason)


@app.post('/api/documents/{doc_id}/restore', dependencies=[Depends(require_lifecycle_confirmation)])
def restore_document(doc_id: uuid.UUID, payload: RestoreRequest):
    return change_lifecycle(doc_id, 'restore')


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    document_type: Literal['TRANSFER_DECISION', 'NEW_EMPLOYEE', 'APPOINTMENT_DECISION', 'CONCURRENT_APPOINTMENT_DECISION']


@app.post('/api/documents/{doc_id}/classify', dependencies=[Depends(require_lifecycle_confirmation)])
async def confirm_document_type(doc_id: uuid.UUID, payload: ClassifyRequest):
    with SessionLocal() as session:
        record = session.get(Document, doc_id)
        if not record:
            raise HTTPException(404, detail='Không tìm thấy tài liệu.')
        if record.revoked_at is not None or record.status == 'VERIFIED':
            raise HTTPException(409, detail='Không phân loại lại tài liệu đã xác minh hoặc thu hồi.')
        path, stamp = get_original_path(record.image_path), record.updated_at
    if not path.is_file():
        raise HTTPException(404, detail='Không tìm thấy ảnh gốc.')
    confidence, result, _, _ = await run_in_threadpool(recognize, path.read_bytes(), manual_type=payload.document_type)
    with SessionLocal() as session:
        record = session.scalar(select(Document).where(Document.id == doc_id).with_for_update())
        if not record:
            raise HTTPException(404, detail='Không tìm thấy tài liệu.')
        if record.updated_at != stamp or record.revoked_at is not None or record.status == 'VERIFIED':
            raise HTTPException(409, detail='Tài liệu đã thay đổi. Tải lại trước khi xác nhận loại.')
        employee_before = record.document_type == NEW_EMPLOYEE
        previous_grade = {**current_grade(record), 'chuc_vu': record.chuc_vu} if employee_before else {}
        apply_processing(record, result, confidence)
        updated_grade = {**current_grade(record), 'chuc_vu': record.chuc_vu} if record.document_type == NEW_EMPLOYEE else {}
        if previous_grade != updated_grade:
            session.add(DocumentGradeEvent(document_id=record.id, previous=previous_grade, current=updated_grade, actor_id=None))
        session.commit()
        session.refresh(record)
        return {'document': as_record(record)}


@app.get('/api/export/summary')
def export_summary_view(response: Response, q: str = ''):
    # Same rules as the workbook, so the UI can say what will and will not be exported.
    with SessionLocal() as session:
        docs = session.scalars(select(Document).options(defer(Document.raw_text), defer(Document.article1_text))
                               .where(Document.revoked_at.is_(None), *history_filters(None, q))).all()
        records = [as_record(d, light=True) for d in docs]
        summary = export_summary(records)
        fresh = export_summary([r for r in records if not r['exported_at']])
    response.headers['Cache-Control'] = 'private, no-store'
    return {'types': summary, 'reasons': EXPORT_REASONS,
            'exported': sum(v['exported'] for v in summary.values()),
            'excluded': sum(v['excluded'] for v in summary.values()),
            # "Export new": exportable records never marked by an earlier batch.
            'new': sum(v['exported'] for v in fresh.values()),
            'new_types': {kind: value['exported'] for kind, value in fresh.items()}}


XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


@app.post('/api/exports', dependencies=[Depends(require_lifecycle_confirmation)])
def export_new_records():
    """Workbook of exportable records not exported before, marked in one transaction.

    Nothing is deleted or changed except the export mark (updated_at is kept).
    Two simultaneous clicks cannot export the same record twice (row locks).
    """
    with SessionLocal() as session:
        documents = session.scalars(
            select(Document).options(defer(Document.raw_text), defer(Document.article1_text))
            .where(Document.revoked_at.is_(None), Document.exported_at.is_(None), export_ready_condition())
            .order_by(Document.created_at, Document.id).with_for_update(skip_locked=True)).all()
        if not documents:
            raise HTTPException(409, detail='Không có hồ sơ mới đủ điều kiện xuất.')
        rows = [as_record(d, light=True) for d in documents]
        content = build_workspace_xlsx(rows)
        counts = {}
        for row in rows:
            counts[row['document_type']] = counts.get(row['document_type'], 0) + 1
        # The exact bytes sent are stored in the same transaction as the export marks.
        batch = ExportBatch(id=uuid.uuid4(), document_count=len(rows), counts=counts, workbook=content,
                            workbook_sha256=hashlib.sha256(content).hexdigest(), workbook_format=WORKSPACE_FORMAT)
        session.add(batch)
        session.flush()
        session.execute(update(Document).where(Document.id.in_([d.id for d in documents]))
                        .values(exported_at=func.now(), export_batch_id=batch.id, updated_at=Document.updated_at)
                        .execution_options(synchronize_session=False))
        session.commit()
        session.refresh(batch)
        stamp = batch.created_at.astimezone(VN_TIME).strftime('%Y%m%d_%H%M')
    return Response(content=content, media_type=XLSX, headers={
        'Content-Disposition': f'attachment; filename="OCR_nhan_su_moi_{stamp}.xlsx"', 'Cache-Control': 'no-store',
        'X-OCR-Export-Batch': str(batch.id), 'X-OCR-Export-Count': str(len(rows)),
        'Access-Control-Expose-Headers': 'X-OCR-Export-Batch, X-OCR-Export-Count'})


@app.get('/api/exports')
def export_batches(response: Response, limit: int = Query(20, ge=1, le=200)):
    with SessionLocal() as session:
        batches = session.scalars(select(ExportBatch).order_by(desc(ExportBatch.created_at)).limit(limit)).all()
        pending = session.scalar(select(func.count()).select_from(Document).where(
            Document.revoked_at.is_(None), Document.exported_at.is_(None), export_ready_condition()))
        ids = [b.id for b in batches]
        stored = dict(session.execute(select(ExportBatch.id, ExportBatch.workbook.is_not(None)).where(ExportBatch.id.in_(ids))).all()) if ids else {}
        present = dict(session.execute(select(Document.export_batch_id, func.count()).where(Document.export_batch_id.in_(ids))
                                       .group_by(Document.export_batch_id)).all()) if ids else {}
        edited = dict(session.execute(select(Document.export_batch_id, func.count()).join(ExportBatch, ExportBatch.id == Document.export_batch_id)
                                      .where(Document.export_batch_id.in_(ids), Document.updated_at > ExportBatch.created_at)
                                      .group_by(Document.export_batch_id)).all()) if ids else {}
    response.headers['Cache-Control'] = 'private, no-store'
    return {'new': pending, 'batches': [{
        'id': str(b.id), 'created_at': b.created_at.isoformat(), 'document_count': b.document_count, 'counts': b.counts,
        'snapshot': export_snapshot_state(b, stored.get(b.id, False)), 'workbook_format': b.workbook_format,
        # Only meaningful without an original: how far a reconstruction may differ.
        'records_missing': b.document_count - present.get(b.id, 0), 'records_edited_since': edited.get(b.id, 0)}
        for b in batches]}


def export_snapshot_state(batch, has_workbook):
    if has_workbook:
        return 'ORIGINAL'
    return 'PURGED' if batch.workbook_purged_at else 'NOT_STORED'


@app.get('/api/exports/{batch_id}.xlsx')
def export_batch_again(batch_id: uuid.UUID):
    """Download a past batch again.

    v0.6.7+: the stored original file, byte for byte (checked against its SHA-256).
    Earlier batches never kept their file: the response is a reconstruction from the
    records' current values in the current layout, labelled as such in the file name
    and headers. It is never presented as the original.
    """
    with SessionLocal() as session:
        batch = session.get(ExportBatch, batch_id, options=[undefer(ExportBatch.workbook)])
        if not batch:
            raise HTTPException(404, detail='Không tìm thấy lần xuất.')
        stamp = batch.created_at.astimezone(VN_TIME).strftime('%Y%m%d_%H%M')
        expose = {'Cache-Control': 'no-store', 'Access-Control-Expose-Headers': 'X-OCR-Export-Snapshot'}
        if batch.workbook is not None:
            if hashlib.sha256(batch.workbook).hexdigest() != batch.workbook_sha256:
                raise HTTPException(500, detail='Bản lưu của lần xuất không khớp mã kiểm tra. Không tải bản lỗi.')
            return Response(content=batch.workbook, media_type=XLSX, headers={
                **expose, 'Content-Disposition': f'attachment; filename="OCR_nhan_su_moi_{stamp}.xlsx"',
                'X-OCR-Export-Snapshot': 'ORIGINAL', 'X-OCR-Export-Sha256': batch.workbook_sha256})
        state = export_snapshot_state(batch, False)
        documents = session.scalars(select(Document).options(defer(Document.raw_text), defer(Document.article1_text))
                                    .where(Document.export_batch_id == batch_id).order_by(Document.created_at, Document.id)).all()
        content = build_workspace_xlsx([as_record(d, light=True) for d in documents])
    return Response(content=content, media_type=XLSX, headers={
        **expose, 'Content-Disposition': f'attachment; filename="OCR_nhan_su_moi_{stamp}_TAI_TAO_du_lieu_hien_tai.xlsx"',
        'X-OCR-Export-Snapshot': 'RECONSTRUCTED_' + state})


@app.get('/api/export.xlsx')
def export_xlsx(q: str = ''):
    with SessionLocal() as session:
        # Export always excludes revoked records, including when browsing All.
        stmt = select(Document).where(Document.revoked_at.is_(None),
            Document.classification_status == 'CONFIRMED',
            Document.status.in_(['SUCCESS', 'VERIFIED']),
            Document.document_type.in_(SUPPORTED_TYPES), *history_filters(None, q)).order_by(Document.created_at, Document.id)
        rows = [as_record(d, light=True) for d in session.scalars(stmt.options(defer(Document.raw_text), defer(Document.article1_text))).all()]
    output = build_workspace_xlsx(rows)
    return Response(content=output, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers={'Content-Disposition': 'attachment; filename="OCR_nhan_su.xlsx"', 'Cache-Control':'no-store'})
