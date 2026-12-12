"""PostgreSQL only; store image metadata and extraction, not image BLOBs."""
from __future__ import annotations
import os
import unicodedata
import uuid
from datetime import date, datetime, timezone
from sqlalchemy import create_engine, Date, DateTime, Integer, LargeBinary, String, Text, BigInteger, Index, func, or_, ForeignKey, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from dotenv import load_dotenv
from app.search import ACCENT_SOURCE, ACCENT_TARGET, fold_accents
from pathlib import Path
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

# No credential in source: the password comes from DATABASE_URL (.env or the runtime environment).
DATABASE_URL = os.environ.get('DATABASE_URL', 'postgresql+psycopg://ocr_user@127.0.0.1:5433/ocr_decisions')
if not DATABASE_URL.startswith('postgresql+'):
    raise RuntimeError('Ứng dụng v0.2 yêu cầu PostgreSQL; DATABASE_URL phải dùng postgresql+...')


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = 'documents'
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sha256: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(250), nullable=False)
    image_path: Mapped[str] = mapped_column(String(400), nullable=False, unique=True)
    content_type: Mapped[str] = mapped_column(String(60), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, default='', nullable=False)
    article1_text: Mapped[str] = mapped_column(Text, default='', nullable=False)
    ocr_confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default='REVIEW')
    warnings: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    ocr_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    ho_ten: Mapped[str] = mapped_column(String(250), default='', nullable=False)
    chuc_vu: Mapped[str] = mapped_column(String(250), default='', nullable=False)
    so_dien_thoai: Mapped[str] = mapped_column(String(40), default='', nullable=False)
    cong_trinh_hien_tai: Mapped[str] = mapped_column(Text, default='', nullable=False)
    cong_trinh_dieu_chuyen: Mapped[str] = mapped_column(Text, default='', nullable=False)
    ngay_dieu_chuyen: Mapped[date | None] = mapped_column(Date, nullable=True)
    # New uploads explicitly dispatch by type; UNKNOWN is never a transfer default.
    document_type: Mapped[str] = mapped_column(String(32), nullable=False, default='UNKNOWN', server_default='UNKNOWN')
    classification_status: Mapped[str] = mapped_column(String(12), nullable=False, default='REVIEW', server_default='REVIEW')
    classification_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default='{}')
    processing_metrics: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default='{}')
    ngay_gia_nhap: Mapped[date | None] = mapped_column(Date, nullable=True)
    cap_bac: Mapped[str | None] = mapped_column(String(2), nullable=True)
    grade_status: Mapped[str | None] = mapped_column(String(12), nullable=True)
    grade_source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    matched_rule: Mapped[str | None] = mapped_column(String(60), nullable=True)
    mapping_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    so_quyet_dinh: Mapped[str | None] = mapped_column(String(100), nullable=True)
    chuc_vu_cu: Mapped[str | None] = mapped_column(String(250), nullable=True)
    chuc_vu_moi: Mapped[str | None] = mapped_column(String(250), nullable=True)
    ngay_ky: Mapped[date | None] = mapped_column(Date, nullable=True)
    ngay_hieu_luc: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Kiêm nhiệm (migration 7): the concurrent role/project, kept apart from the
    # current role (chuc_vu) and current project (cong_trinh_hien_tai).
    chuc_vu_kiem_nhiem: Mapped[str | None] = mapped_column(String(250), nullable=True)
    cong_trinh_kiem_nhiem: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Migration 8: email printed in a Kiêm nhiệm decision (optional, as read).
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    # Migration 9: set once when the record goes out in an "export new" batch.
    exported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    export_batch_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    # Migration 10: Nhân viên mới biography read from the poster (optional, as read).
    # Place of work reuses cong_trinh_hien_tai and the phone reuses so_dien_thoai.
    ngay_sinh: Mapped[date | None] = mapped_column(Date, nullable=True)
    chuyen_nganh: Mapped[str | None] = mapped_column(String(250), nullable=True)
    kinh_nghiem: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ngay_bat_dau_cong_tac: Mapped[date | None] = mapped_column(Date, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Prototype has no authenticated actor. Never accept identity from a client.
    revoked_by: Mapped[str | None] = mapped_column(String(250), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


Index('ix_documents_name_created', Document.ho_ten, Document.created_at)
Index('ix_documents_type_validity_created', Document.document_type, Document.revoked_at, Document.created_at)


class DocumentLifecycleEvent(Base):
    __tablename__ = 'document_lifecycle_events'
    __table_args__ = (
        CheckConstraint("action IN ('revoke', 'restore')", name='ck_lifecycle_action'),
        CheckConstraint("action <> 'revoke' OR (reason IS NOT NULL AND length(trim(reason)) > 0)", name='ck_revoke_reason'),
        Index('ix_lifecycle_document_time', 'document_id', 'created_at'),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('documents.id', ondelete='RESTRICT'), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_id: Mapped[str | None] = mapped_column(String(250), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class DocumentGradeEvent(Base):
    """Grade/title changes, atomic with the document edit; no invented actor."""
    __tablename__ = 'document_grade_events'
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('documents.id', ondelete='RESTRICT'), nullable=False, index=True)
    previous: Mapped[dict] = mapped_column(JSONB, nullable=False)
    current: Mapped[dict] = mapped_column(JSONB, nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(250), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class DocumentFieldEvent(Base):
    """Migration 12: audit of fields supplemented by "đọc lại" (apply/pending/confirm/discard).

    ON DELETE CASCADE (not RESTRICT like older audit tables) so permanent deletion
    still works if the app is rolled back to a version that does not know this table."""
    __tablename__ = 'document_field_events'
    __table_args__ = (
        CheckConstraint("action IN ('supplement_applied', 'supplement_pending', 'supplement_confirmed', "
                        "'supplement_discarded', 'supplement_superseded')", name='ck_field_event_action'),
        Index('ix_field_events_document_time', 'document_id', 'created_at'),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('documents.id', ondelete='CASCADE'), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    field: Mapped[str] = mapped_column(String(40), nullable=False)
    previous: Mapped[str | None] = mapped_column(Text, nullable=True)
    current: Mapped[str | None] = mapped_column(Text, nullable=True)
    detail: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    actor_id: Mapped[str | None] = mapped_column(String(250), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ExportBatch(Base):
    """One "export new records" download: which records were marked, and when."""
    __tablename__ = 'document_export_batches'
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_count: Mapped[int] = mapped_column(Integer, nullable=False)
    counts: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    # Migration 11: the exact file sent to the user, kept unchanged for re-download.
    # NULL for batches exported before v0.6.7 (no original was kept) and for
    # snapshots removed because a record in them was permanently deleted.
    workbook: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)
    workbook_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    workbook_format: Mapped[str | None] = mapped_column(String(40), nullable=True)
    workbook_purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    workbook_purge_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)


class DocumentPermanentDeletion(Base):
    """Minimal audit receipt and durable image cleanup job."""
    __tablename__ = 'document_permanent_deletions'
    __table_args__ = (
        CheckConstraint("cleanup_status IN ('PENDING', 'DELETED', 'MISSING', 'RETAINED_SHARED')",
                        name='ck_delete_cleanup_status'),
        CheckConstraint("(cleanup_status = 'PENDING' AND image_path IS NOT NULL AND sha256 IS NOT NULL) OR "
                        "(cleanup_status <> 'PENDING' AND image_path IS NULL AND sha256 IS NULL AND last_error IS NULL)",
                        name='ck_delete_cleanup_metadata'),
    )
    document_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    actor_id: Mapped[str] = mapped_column(String(250), nullable=False)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    cleanup_status: Mapped[str] = mapped_column(String(20), nullable=False, default='PENDING')
    image_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(40), nullable=True)


class DocumentDeletionBatch(Base):
    """Frozen UUID/revocation selection and durable commit identity."""
    __tablename__ = 'document_deletion_batches'
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    selection: Mapped[dict] = mapped_column(JSONB, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


def history_filters(document_type, query):
    conditions = []
    if document_type:
        conditions.append(Document.document_type == document_type)
    if query.strip():
        # Accent-insensitive: "nguyen van an" matches "Nguyễn Văn An".
        keyword = f'%{fold_accents(unicodedata.normalize("NFC", query.strip()[:100]))}%'
        search = [Document.ho_ten]
        if not document_type or document_type == 'TRANSFER_DECISION':
            search.extend((Document.cong_trinh_hien_tai, Document.cong_trinh_dieu_chuyen))
        if not document_type or document_type == 'CONCURRENT_APPOINTMENT_DECISION':
            search.append(Document.cong_trinh_kiem_nhiem)
            if document_type:
                search.append(Document.cong_trinh_hien_tai)
        conditions.append(or_(*(func.lower(func.translate(column, ACCENT_SOURCE, ACCENT_TARGET)).like(keyword)
                                for column in search)))
    return conditions


def create_database_engine():
    return create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5, max_overflow=5, connect_args={'connect_timeout': 5})


engine = create_database_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db():
    from app.schema_migrations import initialize_schema
    initialize_schema(engine, Base.metadata)
