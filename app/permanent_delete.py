"""Permanently delete explicitly confirmed revoked records and clean up their files."""
from datetime import datetime, timedelta, timezone
from time import monotonic
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import delete, func, or_, select, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import load_only
from app.authorization import require_delete_intent
from app.db import (Document, DocumentDeletionBatch, DocumentGradeEvent, DocumentLifecycleEvent,
                    DocumentPermanentDeletion, ExportBatch, SessionLocal, history_filters)
from app.storage import remove_unreferenced_original

router = APIRouter()
MAX_BATCH_SIZE = 100
PREVIEW_LIFETIME = timedelta(minutes=10)
CLEANUP_BUDGET_SECONDS = 3


def lock_image(session, digest):
    """Serialize upload attachment and cleanup for the same original bytes."""
    key = int.from_bytes(bytes.fromhex(digest[:16]), 'big', signed=True)
    session.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': key})


class TypedConfirmation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    confirmation: Literal['XÓA VĨNH VIỄN']


class PermanentDeleteRequest(TypedConfirmation):
    revoked_at: AwareDatetime


class SelectedDocument(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: UUID
    revoked_at: AwareDatetime


class RevokedFilter(BaseModel):
    model_config = ConfigDict(extra='forbid')
    q: str = ''
    document_type: Literal['TRANSFER_DECISION', 'NEW_EMPLOYEE', 'UNKNOWN', 'APPOINTMENT_DECISION', 'CONCURRENT_APPOINTMENT_DECISION'] | None = None


class BatchPreview(BaseModel):
    model_config = ConfigDict(extra='forbid')
    items: list[SelectedDocument] | None = Field(default=None, min_length=1, max_length=MAX_BATCH_SIZE)
    match: RevokedFilter | None = None

    @model_validator(mode='after')
    def check_scope(self):
        if (self.items is None) == (self.match is None):
            raise ValueError('Chọn đúng một phạm vi xóa.')
        if self.items and len({item.id for item in self.items}) != len(self.items):
            raise ValueError('Mỗi UUID chỉ được chọn một lần.')
        return self


def report_delete_conflict():
    raise HTTPException(409, detail='Phạm vi thu hồi đã thay đổi. Hãy tải lại và chọn lại hồ sơ.')


def stage_deletions(session, records):
    # The two audit FKs use RESTRICT. Erase only rows for confirmed UUIDs.
    ids = [record.id for record in records]
    # The deletion promise covers related data: an export snapshot that contains a
    # deleted record is removed (never edited). The batch row and its counts stay.
    batches = {record.export_batch_id for record in records if record.export_batch_id}
    if batches:
        session.execute(update(ExportBatch).where(ExportBatch.id.in_(batches), ExportBatch.workbook.is_not(None))
                        .values(workbook=None, workbook_purged_at=func.now(), workbook_purge_reason='PERMANENT_DELETE')
                        .execution_options(synchronize_session=False))
    for event_table in (DocumentGradeEvent, DocumentLifecycleEvent):
        session.execute(delete(event_table).where(event_table.document_id.in_(ids)))
    jobs = []
    for record in records:
        job = DocumentPermanentDeletion(document_id=record.id, actor_id='ANONYMOUS_LAN',
                                        image_path=record.image_path, sha256=record.sha256)
        session.add(job)
        session.delete(record)
        jobs.append(job)
    session.flush()
    return [receipt(job) for job in jobs]


def receipt(job):
    return {'document_id': str(job.document_id), 'deleted_at': job.deleted_at.isoformat(),
            'cleanup_status': job.cleanup_status, 'cleanup_error': job.last_error}


def cleanup_image(doc_id, *, bounded=False):
    with SessionLocal.begin() as session:
        if bounded:
            session.execute(text("SET LOCAL lock_timeout = '750ms'"))
            session.execute(text("SET LOCAL statement_timeout = '1500ms'"))
        job = session.scalar(select(DocumentPermanentDeletion)
                             .where(DocumentPermanentDeletion.document_id == doc_id).with_for_update())
        if job is None:
            raise HTTPException(404, detail='Không tìm thấy biên nhận xóa.')
        if job.cleanup_status != 'PENDING':
            return receipt(job)
        # Writers register the file and its DB reference under the same lock.
        # Check both keys so a re-upload or an existing reference is retained.
        if len(job.sha256) != 64 or any(char not in '0123456789abcdef' for char in job.sha256):
            job.last_error = 'INVALID_ORIGINAL'
            return receipt(job)
        lock_image(session, job.sha256)
        has_reference = session.scalar(select(Document.id).where(or_(
            Document.image_path == job.image_path, Document.sha256 == job.sha256)).limit(1))
        if has_reference:
            job.cleanup_status = 'RETAINED_SHARED'
        else:
            try:
                removed = remove_unreferenced_original(job.image_path, job.sha256)
            except (OSError, ValueError) as exc:
                job.last_error = 'INVALID_ORIGINAL' if isinstance(exc, ValueError) else 'FILESYSTEM_ERROR'
                return receipt(job)
            job.cleanup_status = 'DELETED' if removed else 'MISSING'
        job.image_path = job.sha256 = job.last_error = None
        return receipt(job)


def cleanup_response(doc_id, response):
    result = cleanup_image(doc_id)
    response.status_code = 202 if result['cleanup_status'] == 'PENDING' else 200
    response.headers['Cache-Control'] = 'private, no-store'
    return result


@router.delete('/api/documents/{doc_id}/permanent', dependencies=[Depends(require_delete_intent)])
def permanently_delete(doc_id: UUID, payload: PermanentDeleteRequest, response: Response):
    with SessionLocal.begin() as session:
        record = session.scalar(select(Document).where(Document.id == doc_id).with_for_update())
        if record is None:
            raise HTTPException(404, detail='Không tìm thấy hồ sơ.')
        if record.revoked_at is None or record.revoked_at != payload.revoked_at:
            raise HTTPException(409, detail='Trạng thái thu hồi đã thay đổi. Hãy tải lại danh sách.')
        pending, = stage_deletions(session, [record])
    try:
        return cleanup_response(doc_id, response)
    except SQLAlchemyError:
        # Record deletion committed. A later retry can complete/verify cleanup.
        response.status_code = 202
        response.headers['Cache-Control'] = 'private, no-store'
        return {**pending, 'cleanup_error': 'CLEANUP_NOT_VERIFIED'}


def limit_batch_statements(session):
    session.execute(text("SET LOCAL lock_timeout = '2s'"))
    session.execute(text("SET LOCAL statement_timeout = '5s'"))


@router.post('/api/permanent-deletions/batches/preview', dependencies=[Depends(require_delete_intent)])
def preview_batch(payload: BatchPreview, response: Response):
    now = datetime.now(timezone.utc)
    with SessionLocal.begin() as session:
        limit_batch_statements(session)
        if payload.items is None:
            conditions = history_filters(payload.match.document_type, payload.match.q)
        else:
            requested = {item.id: item.revoked_at for item in payload.items}
            conditions = [Document.id.in_(requested)]
        records = session.execute(select(Document.id, Document.revoked_at, Document.image_path, Document.sha256,
                                         Document.ho_ten, Document.document_type)
                                  .where(Document.revoked_at.is_not(None), *conditions)
                                  .order_by(Document.id).limit(MAX_BATCH_SIZE + 1)).all()
        if len(records) > MAX_BATCH_SIZE:
            raise HTTPException(422, detail=f'Tối đa {MAX_BATCH_SIZE} hồ sơ mỗi lô. Hãy thu hẹp phạm vi.')
        if not records or (payload.items is not None and {row.id: row.revoked_at for row in records} != requested):
            report_delete_conflict()
        ids = [row.id for row in records]
        paths = {row.image_path for row in records}
        hashes = {row.sha256 for row in records}
        shared = session.execute(select(Document.image_path, Document.sha256).where(Document.id.not_in(ids), or_(
            Document.image_path.in_(paths), Document.sha256.in_(hashes)))).all()
        shared_paths = {row.image_path for row in shared}
        shared_hashes = {row.sha256 for row in shared}
        expected_images = len({row.image_path for row in records
                               if row.image_path not in shared_paths and row.sha256 not in shared_hashes})
        expired = select(DocumentDeletionBatch.id).where(DocumentDeletionBatch.committed_at.is_(None),
            DocumentDeletionBatch.expires_at <= now).limit(MAX_BATCH_SIZE).with_for_update(skip_locked=True)
        session.execute(delete(DocumentDeletionBatch).where(DocumentDeletionBatch.id.in_(expired)))
        batch = DocumentDeletionBatch(selection={str(row.id): row.revoked_at.isoformat() for row in records},
                                      expires_at=now + PREVIEW_LIFETIME)
        session.add(batch)
        session.flush()
        response.headers['Cache-Control'] = 'private, no-store'
        return {'batch_id': str(batch.id), 'expires_at': batch.expires_at.isoformat(), 'count': len(records),
                'estimated_images': expected_images, 'document_ids': list(batch.selection),
                'sample': [{'id': str(row.id), 'name': row.ho_ten, 'document_type': row.document_type}
                           for row in records[:8]]}


def batch_receipts(session, ids):
    jobs = session.scalars(select(DocumentPermanentDeletion)
                           .where(DocumentPermanentDeletion.document_id.in_(ids))
                           .order_by(DocumentPermanentDeletion.document_id)).all()
    if len(jobs) != len(ids):
        raise HTTPException(503, detail='Chưa đọc đủ biên nhận cho lô đã xóa.')
    return [receipt(job) for job in jobs]


def batch_response(batch_id, results, response):
    pending = sum(job['cleanup_status'] == 'PENDING' for job in results)
    response.status_code = 202 if pending else 200
    response.headers['Cache-Control'] = 'private, no-store'
    return {'batch_id': str(batch_id), 'deleted': len(results), 'failed': 0, 'pending': pending, 'results': results}


@router.post('/api/permanent-deletions/batches/{batch_id}/commit', dependencies=[Depends(require_delete_intent)])
def commit_batch(batch_id: UUID, payload: TypedConfirmation, response: Response):
    try:
        with SessionLocal.begin() as session:
            limit_batch_statements(session)
            batch = session.get(DocumentDeletionBatch, batch_id, with_for_update=True)
            if batch is None:
                raise HTTPException(404, detail='Không tìm thấy bản xem trước của lô xóa.')
            revisions = {UUID(key): datetime.fromisoformat(value) for key, value in batch.selection.items()}
            if batch.committed_at is not None:
                return batch_response(batch_id, batch_receipts(session, revisions), response)
            now = datetime.now(timezone.utc)
            if batch.expires_at <= now:
                raise HTTPException(410, detail='Xác nhận đã hết hạn. Hãy xem trước lô xóa mới.')
            records = session.scalars(select(Document).options(load_only(
                Document.id, Document.revoked_at, Document.image_path, Document.sha256)).where(Document.id.in_(revisions))
                                      .order_by(Document.id).with_for_update()).all()
            if {row.id: row.revoked_at for row in records} != revisions:
                report_delete_conflict()
            results = stage_deletions(session, records)
            batch.committed_at = now
    except SQLAlchemyError as exc:
        raise HTTPException(503, detail='Chưa xác minh được kết quả lô xóa. Hãy kiểm tra hoặc gửi lại cùng mã lô.') from exc

    # Acknowledge DB commit even when storage cleanup cannot finish in this request.
    deadline = monotonic() + CLEANUP_BUDGET_SECONDS
    for index, result in enumerate(results):
        if monotonic() >= deadline:
            break
        try:
            results[index] = cleanup_image(UUID(result['document_id']), bounded=True)
        except SQLAlchemyError:
            result['cleanup_error'] = 'CLEANUP_NOT_VERIFIED'
    return batch_response(batch_id, results, response)


@router.get('/api/permanent-deletions/batches/{batch_id}')
def get_batch(batch_id: UUID, response: Response):
    with SessionLocal() as session:
        batch = session.get(DocumentDeletionBatch, batch_id)
        if batch is None or batch.committed_at is None:
            raise HTTPException(404, detail='Chưa có biên nhận cho lô xóa này.')
        return batch_response(batch_id, batch_receipts(session, [UUID(key) for key in batch.selection]), response)


@router.get('/api/permanent-deletions/{doc_id}')
def get_permanent_deletion(doc_id: UUID, response: Response):
    with SessionLocal() as session:
        job = session.get(DocumentPermanentDeletion, doc_id)
        if job is None:
            raise HTTPException(404, detail='Không tìm thấy biên nhận xóa.')
        response.headers['Cache-Control'] = 'private, no-store'
        return receipt(job)


@router.post('/api/permanent-deletions/{doc_id}/retry', dependencies=[Depends(require_delete_intent)])
def retry_permanent_deletion(doc_id: UUID, response: Response):
    return cleanup_response(doc_id, response)
