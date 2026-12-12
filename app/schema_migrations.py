"""Additive PostgreSQL migration 1; no data deletion, reset, or downgrade.

Runs in the startup transaction on the configured database. Existing document
values stay intact; new nullable lifecycle columns initially contain NULL.
This small versioned runner is not Alembic. Only upgrade, never auto-drop.
"""
from sqlalchemy import text


def initialize_schema(engine, metadata):
    with engine.begin() as connection:
        # Serialize concurrent app startups and bound waits for DDL/row locks.
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(text('SELECT pg_advisory_xact_lock(184731, 1)'))
        # create_all creates missing tables only; it cannot alter legacy tables.
        metadata.create_all(connection)
        connection.execute(text('''
            CREATE TABLE IF NOT EXISTS ocr_schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        '''))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 1')):
            connection.execute(text('''
            ALTER TABLE documents
                ADD COLUMN IF NOT EXISTS revoked_at TIMESTAMPTZ,
                ADD COLUMN IF NOT EXISTS revoked_reason TEXT,
                ADD COLUMN IF NOT EXISTS revoked_by VARCHAR(250)
            '''))
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (1)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 2')):
            connection.execute(text('''
                ALTER TABLE documents
                    ADD COLUMN IF NOT EXISTS document_type VARCHAR(32) NOT NULL DEFAULT 'UNKNOWN',
                    ADD COLUMN IF NOT EXISTS classification_status VARCHAR(12) NOT NULL DEFAULT 'REVIEW',
                    ADD COLUMN IF NOT EXISTS classification_json JSONB NOT NULL DEFAULT '{}'::jsonb,
                    ADD COLUMN IF NOT EXISTS processing_metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
                    ADD COLUMN IF NOT EXISTS ngay_gia_nhap DATE
            '''))
            from app.document_classifier import classify_document, TRANSFER
            # Stream legacy rows; change ONLY new metadata, never the original
            # fields, SHA, timestamps, JSON/OCR, revocation or audit history.
            rows = connection.execute(text('''
                SELECT id, raw_text, article1_text, status FROM documents
                WHERE document_type = 'UNKNOWN'
            ''').execution_options(stream_results=True))
            for row in rows:
                result = classify_document(row.raw_text or row.article1_text)
                reviewed_legacy = row.status == 'VERIFIED' and bool((row.article1_text or '').strip())
                if result.document_type == TRANSFER or reviewed_legacy:
                    connection.execute(text('''UPDATE documents SET document_type='TRANSFER_DECISION',
                        classification_status='CONFIRMED', classification_json=CAST(:proof AS jsonb)
                        WHERE id=:id'''), {'id':row.id, 'proof':'{"method":"legacy_transfer_evidence","confidence_is_probability":false}'})
            rows.close()
            connection.execute(text('''CREATE INDEX IF NOT EXISTS ix_documents_type_validity_created
                ON documents (document_type, revoked_at, created_at)'''))
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (2)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 3')):
            # Expand only. Legacy rows remain NULL, with no title-based backfill.
            connection.execute(text('''ALTER TABLE documents
                ADD COLUMN IF NOT EXISTS cap_bac VARCHAR(2),
                ADD COLUMN IF NOT EXISTS grade_status VARCHAR(12),
                ADD COLUMN IF NOT EXISTS grade_source VARCHAR(20),
                ADD COLUMN IF NOT EXISTS matched_rule VARCHAR(60),
                ADD COLUMN IF NOT EXISTS mapping_version VARCHAR(40)'''))
            connection.execute(text('''ALTER TABLE documents ADD CONSTRAINT ck_employee_grade
                CHECK ((cap_bac IS NULL OR cap_bac IN ('1','2A','2B','2C','2D','3A','3B','4A','5','6'))
                  AND (grade_status IS NULL OR grade_status IN ('SUGGESTED','CONFIRMED','REVIEW'))
                  AND (grade_source IS NULL OR grade_source IN ('TITLE_MAPPING','MANUAL'))
                  AND (grade_status IS DISTINCT FROM 'CONFIRMED' OR (cap_bac IS NOT NULL AND grade_source IS NOT NULL)))'''))
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (3)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 4')):
            # The table (and its constraints) is created by metadata above.
            # Existing documents and audit rows need no data migration.
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (4)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 5')):
            # The preview/commit table above needs no data migration.
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (5)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 6')):
            connection.execute(text('''ALTER TABLE documents
                ADD COLUMN IF NOT EXISTS so_quyet_dinh VARCHAR(100),
                ADD COLUMN IF NOT EXISTS chuc_vu_cu VARCHAR(250),
                ADD COLUMN IF NOT EXISTS chuc_vu_moi VARCHAR(250),
                ADD COLUMN IF NOT EXISTS ngay_ky DATE,
                ADD COLUMN IF NOT EXISTS ngay_hieu_luc DATE'''))
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (6)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 7')):
            # Kiêm nhiệm: expand only. Existing rows stay NULL; no document is
            # reclassified. Older app versions ignore these nullable columns.
            connection.execute(text('''ALTER TABLE documents
                ADD COLUMN IF NOT EXISTS chuc_vu_kiem_nhiem VARCHAR(250),
                ADD COLUMN IF NOT EXISTS cong_trinh_kiem_nhiem TEXT'''))
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (7)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 8')):
            # Email for Kiêm nhiệm: expand only, NULL for every existing row.
            connection.execute(text('ALTER TABLE documents ADD COLUMN IF NOT EXISTS email VARCHAR(254)'))
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (8)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 9')):
            # Export-new marks: expand only. Existing rows stay "not yet exported";
            # the batch table is created by metadata above.
            connection.execute(text('''ALTER TABLE documents
                ADD COLUMN IF NOT EXISTS exported_at TIMESTAMPTZ,
                ADD COLUMN IF NOT EXISTS export_batch_id UUID'''))
            connection.execute(text('CREATE INDEX IF NOT EXISTS ix_documents_export_batch_id ON documents (export_batch_id)'))
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (9)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 10')):
            # Nhân viên mới biography: expand only, NULL for every existing row (no backfill,
            # no re-OCR). Older app versions ignore these nullable columns.
            connection.execute(text('''ALTER TABLE documents
                ADD COLUMN IF NOT EXISTS ngay_sinh DATE,
                ADD COLUMN IF NOT EXISTS chuyen_nganh VARCHAR(250),
                ADD COLUMN IF NOT EXISTS kinh_nghiem VARCHAR(100),
                ADD COLUMN IF NOT EXISTS ngay_bat_dau_cong_tac DATE'''))
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (10)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 11')):
            # Immutable export snapshots. Expand only: earlier batches keep NULL (their
            # original file was never stored and is not reconstructed here).
            connection.execute(text('''ALTER TABLE document_export_batches
                ADD COLUMN IF NOT EXISTS workbook BYTEA,
                ADD COLUMN IF NOT EXISTS workbook_sha256 VARCHAR(64),
                ADD COLUMN IF NOT EXISTS workbook_format VARCHAR(40),
                ADD COLUMN IF NOT EXISTS workbook_purged_at TIMESTAMPTZ,
                ADD COLUMN IF NOT EXISTS workbook_purge_reason VARCHAR(40)'''))
            # A stored snapshot can be removed (permanent deletion) but never replaced or added later.
            connection.execute(text('''CREATE OR REPLACE FUNCTION ocr_export_snapshot_immutable() RETURNS trigger AS $$
                BEGIN
                    IF OLD.workbook IS NOT NULL AND NEW.workbook IS NOT NULL
                            AND (NEW.workbook IS DISTINCT FROM OLD.workbook OR NEW.workbook_sha256 IS DISTINCT FROM OLD.workbook_sha256) THEN
                        RAISE EXCEPTION 'export snapshot is immutable';
                    END IF;
                    -- Only stored when the batch is created: never added later, so a
                    -- reconstruction can never be stored as if it were the original.
                    IF OLD.workbook IS NULL AND NEW.workbook IS NOT NULL THEN
                        RAISE EXCEPTION 'export snapshot can only be stored when the export is created';
                    END IF;
                    RETURN NEW;
                END $$ LANGUAGE plpgsql'''))
            connection.execute(text('DROP TRIGGER IF EXISTS ocr_export_snapshot_immutable ON document_export_batches'))
            connection.execute(text('''CREATE TRIGGER ocr_export_snapshot_immutable BEFORE UPDATE ON document_export_batches
                FOR EACH ROW EXECUTE FUNCTION ocr_export_snapshot_immutable()'''))
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (11)'))
        if not connection.scalar(text('SELECT 1 FROM ocr_schema_migrations WHERE version = 12')):
            # Audit for fields supplemented by re-reading the original. New table only;
            # existing rows untouched. CASCADE keeps permanent deletion working on rollback.
            connection.execute(text('''CREATE TABLE IF NOT EXISTS document_field_events (
                id UUID PRIMARY KEY,
                document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                action VARCHAR(32) NOT NULL,
                field VARCHAR(40) NOT NULL,
                previous TEXT,
                current TEXT,
                detail JSONB NOT NULL DEFAULT '{}'::jsonb,
                actor_id VARCHAR(250),
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                CONSTRAINT ck_field_event_action CHECK (action IN ('supplement_applied', 'supplement_pending',
                    'supplement_confirmed', 'supplement_discarded', 'supplement_superseded')))'''))
            connection.execute(text('CREATE INDEX IF NOT EXISTS ix_field_events_document_time ON document_field_events (document_id, created_at)'))
            connection.execute(text('INSERT INTO ocr_schema_migrations (version) VALUES (12)'))
