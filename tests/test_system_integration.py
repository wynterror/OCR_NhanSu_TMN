"""Real service tests. Never use DATABASE_URL or a production DB as a fallback.

Run through scripts/verify_system.py for a fresh local cluster and database.
No database/table is dropped, truncated or reset by this suite.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4
from zipfile import ZipFile
import importlib
import os
import socket
import sys
from xml.etree import ElementTree as ET

import pytest

pytestmark = pytest.mark.integration


@pytest.fixture(scope='module')
def system(tmp_path_factory):
    # Check the opt-in before importing application/database libraries.
    test_url = os.environ.get('OCR_TEST_DATABASE_URL')
    marker = os.environ.get('OCR_TEST_RUN_ID')
    if not test_url or not marker:
        pytest.skip('Isolated PostgreSQL test URL/run marker not supplied; use scripts/verify_system.py')
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    url = make_url(test_url)
    expected_database = 'ocr_test_' + marker
    if (not url.drivername.startswith('postgresql+') or url.host != '127.0.0.1'
            or not url.port or url.port in (5432, 5433)
            or url.database != expected_database or not marker.isalnum()):
        pytest.fail('Refusing integration tests: database must be an explicitly isolated local test target')
    probe = create_engine(url, connect_args={'connect_timeout': 3})
    try:
        with probe.connect() as connection:
            actual = connection.execute(text('SELECT current_database(), inet_server_port()')).one()
            # A private Docker test maps a random localhost port to container
            # port 5432; the native runner uses the same port on both sides.
            server_port = int(os.environ.get('OCR_TEST_SERVER_PORT', url.port))
            assert actual == (expected_database, server_port)
            assert connection.scalar(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")) == 0, 'Test database must start empty'
    finally:
        probe.dispose()

    with pytest.MonkeyPatch.context() as patch:
        patch.setenv('DATABASE_URL', test_url)
        # Share one private storage root with optional real-image verification.
        expected_root = Path(__file__).resolve().parents[1] / '.cache' / ('system-verification-' + marker) / 'images'
        storage_root = Path(os.environ['STORAGE_DIR']).resolve() if os.environ.get('STORAGE_DIR') else tmp_path_factory.mktemp('ocr-test-images')
        if os.environ.get('STORAGE_DIR') and storage_root != expected_root.resolve():
            pytest.fail('Refusing integration tests: unexpected storage root')
        storage_root.mkdir(parents=True, exist_ok=True)
        patch.setenv('STORAGE_DIR', str(storage_root))
        if 'app.db' in sys.modules:
            assert str(sys.modules['app.db'].engine.url) == str(url), 'Application DB was imported before test isolation'
        db = importlib.import_module('app.db')
        storage = importlib.import_module('app.storage')
        patch.setattr(storage, 'STORAGE_ROOT', storage_root)
        main = importlib.import_module('app.main')
        patch.setattr(main, 'STORAGE_ROOT', storage_root)
        from fastapi.testclient import TestClient
        with TestClient(main.app) as client:
            yield {'client': client, 'db': db, 'main': main, 'root': storage_root, 'url': url}
        db.engine.dispose()


@pytest.fixture(scope='module')
def synthetic_image():
    from PIL import Image, ImageDraw, ImageFont
    font_path = os.environ.get('OCR_TEST_FONT', r'C:\Windows\Fonts\arial.ttf')
    assert Path(font_path).is_file(), 'Provide a font with Vietnamese glyphs via OCR_TEST_FONT'
    font = ImageFont.truetype(font_path, 36)
    image = Image.new('RGB', (1900, 1050), 'white')
    draw = ImageDraw.Draw(image)
    lines = [
        'QUYẾT ĐỊNH KIỂM THỬ - DỮ LIỆU GIẢ LẬP',
        'Điều 1. Điều chuyển công tác đối với ông Nhân Sự Kiểm Thử,',
        'sinh ngày 01/01/1990, là Kỹ sư tại công trình Dự Án A,',
        'nay đến làm Chỉ huy trưởng tại công trình Dự Án B',
        'kể từ ngày 23/11/2026.',
        'SĐT: 0901 234 567',
        'Email: synthetic@example.invalid',
        'Điều 2. Tổ chức thực hiện.',
        'Điều 3. Trách nhiệm thi hành.',
    ]
    for index, line in enumerate(lines):
        draw.text((70, 70 + index * 92), line, font=font, fill='black')
    stream = BytesIO()
    image.save(stream, format='PNG')
    return stream.getvalue()


@pytest.fixture(scope='module')
def uploaded(system, synthetic_image):
    response = system['client'].post('/api/documents', files={'file': ('synthetic.png', synthetic_image, 'image/png')})
    assert response.status_code == 201
    payload = response.json()
    assert payload['duplicate'] is False
    return payload['document']


def test_real_postgresql_and_tesseract_health(system):
    response = system['client'].get('/api/health')
    assert response.status_code == 200
    assert response.json()['database'] == 'postgresql:ok'
    assert response.json()['ocr'] == 'ready'


def test_real_ocr_original_file_and_database_roundtrip(system, uploaded, synthetic_image):
    from sqlalchemy import select, text
    doc_id = UUID(uploaded['id'])
    response = system['client'].get(f'/api/documents/{doc_id}')
    assert response.status_code == 200
    document = response.json()['document']
    assert document['status'] == 'SUCCESS'
    assert document['ho_ten'] == 'Nhân Sự Kiểm Thử'
    assert document['chuc_vu'] == 'Chỉ huy trưởng'
    assert document['cong_trinh_hien_tai'] == 'Dự Án A'
    assert document['cong_trinh_dieu_chuyen'] == 'Dự Án B'
    assert document['ngay_dieu_chuyen'] == '2026-11-23'
    assert document['so_dien_thoai'] == '0901234567'
    assert '@' not in document['raw_text']
    assert '@' not in document['article1_text']
    assert 'Điều 2' not in document['article1_text']
    assert 'Điều 3' not in document['article1_text']
    assert document['raw_text'] and document['confidence'] is not None
    original = system['client'].get(f'/api/documents/{doc_id}/image')
    assert original.status_code == 200
    assert original.content == synthetic_image
    with system['db'].SessionLocal() as session:
        record = session.scalar(select(system['db'].Document).where(system['db'].Document.id == doc_id))
        assert record.sha256 == sha256(synthetic_image).hexdigest()
        assert record.size_bytes == len(synthetic_image)
        assert record.ocr_json['engine'] == 'tesseract'
        assert record.ocr_json['fields']['ngay_dieu_chuyen'] == '2026-11-23'
        assert session.scalar(text('SELECT pg_typeof(ocr_json)::text FROM documents LIMIT 1')) == 'jsonb'
        stored_path = system['root'] / record.image_path
        assert stored_path.resolve().is_relative_to(system['root'].resolve())
        assert stored_path.read_bytes() == synthetic_image


def test_duplicate_sha256_returns_same_record(system, uploaded, synthetic_image):
    from sqlalchemy import func, select
    response = system['client'].post('/api/documents', files={'file': ('duplicate.png', synthetic_image, 'image/png')})
    assert response.status_code == 201
    assert response.json()['duplicate'] is True
    assert response.json()['document']['id'] == uploaded['id']
    with system['db'].SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(system['db'].Document).where(
            system['db'].Document.sha256 == sha256(synthetic_image).hexdigest())) == 1


def test_update_and_export_nine_columns_keep_phone_as_text(system, uploaded):
    fields = {key: uploaded[key] for key in ('ho_ten', 'chuc_vu', 'cong_trinh_hien_tai', 'cong_trinh_dieu_chuyen', 'ngay_dieu_chuyen')}
    fields['so_dien_thoai'] = '0900000000'  # Synthetic phone fixture, never production data.
    response = system['client'].patch(f"/api/documents/{uploaded['id']}", json=fields)
    assert response.status_code == 200
    assert response.json()['document']['status'] == 'VERIFIED'
    reread = system['client'].get(f"/api/documents/{uploaded['id']}").json()['document']
    assert reread['so_dien_thoai'] == fields['so_dien_thoai']
    exported = system['client'].get('/api/export.xlsx')
    assert exported.status_code == 200
    namespace = {'x': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with ZipFile(BytesIO(exported.content)) as archive:
        root = ET.fromstring(archive.read('xl/worksheets/sheet2.xml'))
    rows = root.findall('x:sheetData/x:row', namespace)
    assert len(rows[0].findall('x:c', namespace)) == 9
    cells = rows[1].findall('x:c', namespace)
    assert len(cells) == 9
    assert cells[7].attrib['t'] == 'inlineStr'  # SỐ ĐIỆN THOẠI (column H)
    assert cells[7].find('x:is/x:t', namespace).text == '0900000000'
    import openpyxl
    from datetime import datetime
    workbook = openpyxl.load_workbook(BytesIO(exported.content))
    assert workbook.sheetnames == ['Bổ nhiệm', 'Điều chuyển', 'Nhân viên mới', 'Kiêm nhiệm']
    assert workbook['Điều chuyển']['G2'].value == datetime(2026, 11, 23)
    workbook.close()


def test_invalid_upload_writes_neither_record_nor_image(system):
    from sqlalchemy import func, select
    with system['db'].SessionLocal() as session:
        before = session.scalar(select(func.count()).select_from(system['db'].Document))
    files_before = set(system['root'].rglob('*'))
    response = system['client'].post('/api/documents', files={'file': ('invalid.png', b'not an image', 'image/png')})
    assert response.status_code == 422
    with system['db'].SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(system['db'].Document)) == before
    assert set(system['root'].rglob('*')) == files_before


def test_ocr_exception_keeps_original_and_review_record(system, synthetic_image, monkeypatch):
    from PIL import Image
    # Only the OCR failure is injected; file storage and PostgreSQL are real.
    def failed_ocr(_image):
        raise RuntimeError('Synthetic OCR failure')
    monkeypatch.setattr(system['main'], 'ocr_image', failed_ocr)
    image = Image.open(BytesIO(synthetic_image)).convert('RGB')
    stream = BytesIO()
    image.save(stream, format='BMP')
    raw = stream.getvalue()
    response = system['client'].post('/api/documents', files={'file': ('ocr-failure.bmp', raw, 'image/bmp')})
    assert response.status_code == 201
    document = response.json()['document']
    assert document['status'] == 'REVIEW'
    assert document['raw_text'] == ''
    assert any('OCR chưa đọc được' in warning for warning in document['warnings'])
    assert 'Synthetic OCR failure' not in str(document)  # No raw exception/secret leakage.
    assert system['client'].get(f"/api/documents/{document['id']}/image").content == raw


def test_transaction_rollback_keeps_original_for_retry(system, synthetic_image, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.exc import SQLAlchemyError
    from sqlalchemy.orm import Session
    # Real INSERT/flush occurs, then failure is injected before commit.
    def fail_after_flush(session):
        session.flush()
        raise SQLAlchemyError('Synthetic pre-commit failure')
    raw = synthetic_image + b'isolated-rollback-' + uuid4().hex.encode()
    digest = sha256(raw).hexdigest()
    with monkeypatch.context() as patch:
        patch.setattr(Session, 'commit', fail_after_flush)
        with pytest.raises(SQLAlchemyError, match='Synthetic pre-commit failure'):
            system['client'].post('/api/documents', files={'file': ('rollback.png', raw, 'image/png')})
    with system['db'].SessionLocal() as session:
        assert session.scalar(select(system['db'].Document).where(system['db'].Document.sha256 == digest)) is None
    files = list(system['root'].rglob(digest + '.*'))
    assert len(files) == 1
    assert files[0].read_bytes() == raw
    retried = system['client'].post('/api/documents', files={'file': ('retry.png', raw, 'image/png')})
    assert retried.status_code == 201
    assert retried.json()['duplicate'] is False
    assert system['client'].get(f"/api/documents/{retried.json()['document']['id']}/image").content == raw


def test_health_reports_real_connection_failure(system, monkeypatch):
    from sqlalchemy import create_engine
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        unused_port = probe.getsockname()[1]
    unreachable = create_engine(system['url'].set(port=unused_port), connect_args={'connect_timeout': 1})
    try:
        monkeypatch.setattr(system['main'], 'engine', unreachable)
        response = system['client'].get('/api/health')
        assert response.status_code == 503
    finally:
        unreachable.dispose()


def test_post_commit_refresh_failure_preserves_committed_original(system, synthetic_image, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.exc import SQLAlchemyError
    from sqlalchemy.orm import Session

    def failed_refresh(_session, _record, *args, **kwargs):
        raise SQLAlchemyError('Synthetic post-commit refresh failure')

    raw = synthetic_image + b'isolated-post-commit-' + uuid4().hex.encode()
    digest = sha256(raw).hexdigest()
    with monkeypatch.context() as patch:
        patch.setattr(Session, 'refresh', failed_refresh)
        with pytest.raises(SQLAlchemyError, match='Synthetic post-commit refresh failure'):
            system['client'].post('/api/documents', files={'file': ('post-commit.png', raw, 'image/png')})
    with system['db'].SessionLocal() as session:
        record = session.scalar(select(system['db'].Document).where(system['db'].Document.sha256 == digest))
        assert record is not None, 'The transaction already committed before refresh failed'
        document_id = record.id
    response = system['client'].get(f'/api/documents/{document_id}/image')
    assert response.status_code == 200, 'A post-commit response failure must not delete a committed image'
    assert response.content == raw
    retried = system['client'].post('/api/documents', files={'file': ('retry.png', raw, 'image/png')})
    assert retried.status_code == 201
    assert retried.json()['duplicate'] is True
    assert retried.json()['document']['id'] == str(document_id)


def test_business_null_fields_email_field_only_and_date_column(system, synthetic_image, monkeypatch):
    from datetime import date
    from sqlalchemy import select, text
    from app.ocr import OCRResult
    from tests.test_phone_extraction import ARTICLE
    # Deterministic OCR stub tests the API/storage contract; happy-path OCR above is real.
    source = 'QUYẾT ĐỊNH\nVề việc điều chuyển công tác\n' + ARTICLE + '\nEmail: contact@example.invalid\nĐiều 2. Kết thúc.'
    monkeypatch.setattr(system['main'], 'ocr_image', lambda image: OCRResult(source, 95, [], 'vie+eng', 3, 0.1, 1))
    raw = synthetic_image + b'isolated-null-' + uuid4().hex.encode()
    response = system['client'].post('/api/documents', files={'file': ('null.png', raw, 'image/png')})
    assert response.status_code == 201
    document = response.json()['document']
    assert document['so_dien_thoai'] is None
    # v0.6.4: the Article 1 email is its own field; OCR text surfaces stay redacted.
    assert document['email'] == 'contact@example.invalid'
    assert '@' not in document['raw_text'] and '@' not in document['article1_text']
    with system['db'].SessionLocal() as session:
        record = session.scalar(select(system['db'].Document).where(system['db'].Document.id == UUID(document['id'])))
        assert record.so_dien_thoai == ''  # Legacy NOT NULL column remains compatible.
        assert record.ocr_json['fields']['so_dien_thoai'] is None
        assert set(system['main'].FIELDS) <= set(record.ocr_json['fields'])
        assert record.email == 'contact@example.invalid'
        assert '@' not in record.raw_text and '@' not in record.article1_text
        assert isinstance(record.ngay_dieu_chuyen, date)
        assert session.scalar(text('SELECT pg_typeof(ngay_dieu_chuyen)::text FROM documents LIMIT 1')) == 'date'
    fields = {key: document[key] for key in system['main'].FIELDS}
    saved = system['client'].patch(f"/api/documents/{document['id']}", json=fields)
    assert saved.status_code == 200 and saved.json()['document']['so_dien_thoai'] is None
    edited = system['client'].patch(f"/api/documents/{document['id']}", json={**fields, 'email': 'other@example.invalid', 'verify': False})
    assert edited.status_code == 200 and edited.json()['document']['email'] == 'other@example.invalid'
    rejected = system['client'].patch(f"/api/documents/{document['id']}", json={**fields, 'email': 'not an email'})
    assert rejected.status_code == 422
    from app.document_processing import FIELDS_BY_TYPE
    props = set(system['main'].UpdateFields.model_json_schema()['properties'])
    # Business fields, the grade confirmation, and two save controls (not stored as fields).
    assert props == set().union(*FIELDS_BY_TYPE.values()) | {'grade', 'verify', 'expected_updated_at'}


CONFIRM = {'X-OCR-Action': 'confirm'}


@pytest.fixture
def lifecycle_record(system, synthetic_image):
    return make_lifecycle_record(system, synthetic_image)


def make_lifecycle_record(system, synthetic_image, name=None):
    """Real PostgreSQL and original file; no OCR accuracy claim for this fixture."""
    from datetime import date
    from app.storage import store_original
    raw = synthetic_image + b'lifecycle-test-' + uuid4().hex.encode()
    relative, digest, _ = store_original(raw, '.png')
    record = system['db'].Document(
        sha256=digest, filename='synthetic-lifecycle.png', image_path=relative,
        content_type='image/png', size_bytes=len(raw), raw_text='Nguồn OCR giả lập',
        article1_text='Điều 1. Dữ liệu giả lập', ocr_json={'fields': {'ho_ten': 'Giả lập'}, 'original': True},
        status='VERIFIED', warnings=['synthetic warning'], ho_ten=name or 'Test-' + uuid4().hex,
        document_type='TRANSFER_DECISION', classification_status='CONFIRMED',
        chuc_vu='Kỹ sư', so_dien_thoai='0901234567', cong_trinh_hien_tai='A',
        cong_trinh_dieu_chuyen='B', ngay_dieu_chuyen=date(2026, 11, 23),
    )
    with system['db'].SessionLocal() as session:
        session.add(record)
        session.commit()
        result = {column.name: getattr(record, column.name) for column in record.__table__.columns}
    return {'id': str(record.id), 'raw': raw, 'snapshot': result}


def lifecycle_events(system, doc_id):
    from sqlalchemy import select
    with system['db'].SessionLocal() as session:
        return session.scalars(select(system['db'].DocumentLifecycleEvent).where(
            system['db'].DocumentLifecycleEvent.document_id == UUID(doc_id)
        ).order_by(system['db'].DocumentLifecycleEvent.created_at)).all()


def revoke(system, record, reason='Lý do kiểm thử', **kwargs):
    return system['client'].post(f"/api/documents/{record['id']}/revoke", json={'reason': reason}, headers=CONFIRM, **kwargs)


def test_revoke_preserves_business_data_original_and_unknown_actor(system, lifecycle_record):
    from datetime import datetime
    from sqlalchemy import select
    record = lifecycle_record
    response = revoke(system, record, '  Thu hồi giả lập  ')
    assert response.status_code == 200
    payload = response.json()['document']
    assert datetime.fromisoformat(payload['revoked_at']).tzinfo is not None
    assert payload['revoked_reason'] == 'Thu hồi giả lập'
    assert payload['revoked_by'] is None and payload['status'] == 'VERIFIED'
    with system['db'].SessionLocal() as session:
        saved = session.scalar(select(system['db'].Document).where(system['db'].Document.id == UUID(record['id'])))
        for key, value in record['snapshot'].items():
            if key not in ('revoked_at', 'revoked_reason', 'updated_at'):
                assert getattr(saved, key) == value, key
    assert system['client'].get(f"/api/documents/{record['id']}/image").content == record['raw']
    events = lifecycle_events(system, record['id'])
    assert len(events) == 1 and events[0].action == 'revoke'
    assert events[0].reason == 'Thu hồi giả lập' and events[0].actor_id is None


@pytest.mark.parametrize('body', [{}, {'reason': ''}, {'reason': ' \n\t '}, {'reason': None}, {'reason': 123}, {'reason': 'x' * 2001}])
def test_revoke_requires_valid_reason(system, lifecycle_record, body):
    response = system['client'].post(f"/api/documents/{lifecycle_record['id']}/revoke", json=body, headers=CONFIRM)
    assert response.status_code == 422
    assert not lifecycle_events(system, lifecycle_record['id'])
    assert system['client'].get(f"/api/documents/{lifecycle_record['id']}").json()['document']['revoked_at'] is None


@pytest.mark.parametrize('action,body', [('revoke', {'reason': 'Test'}), ('restore', {})])
def test_lifecycle_missing_document_returns_404(system, action, body):
    assert system['client'].post(f'/api/documents/{uuid4()}/{action}', json=body, headers=CONFIRM).status_code == 404


def test_revoke_twice_is_conflict_without_changing_first_event(system, lifecycle_record):
    first = revoke(system, lifecycle_record).json()['document']
    assert revoke(system, lifecycle_record, 'Không ghi đè').status_code == 409
    current = system['client'].get(f"/api/documents/{lifecycle_record['id']}").json()['document']
    assert current['revoked_at'] == first['revoked_at']
    assert current['revoked_reason'] == first['revoked_reason']
    assert len(lifecycle_events(system, lifecycle_record['id'])) == 1


@pytest.mark.parametrize('headers', [{}, {**CONFIRM, 'Origin': 'https://foreign.example.invalid'}, {**CONFIRM, 'Sec-Fetch-Site': 'cross-site'}])
def test_cross_site_or_unconfirmed_action_is_403_not_user_authorization(system, lifecycle_record, headers):
    for action, body in [('revoke', {'reason': 'Test'}), ('restore', {})]:
        response = system['client'].post(f"/api/documents/{lifecycle_record['id']}/{action}", json=body, headers=headers)
        assert response.status_code == 403
    assert not lifecycle_events(system, lifecycle_record['id'])


def test_client_cannot_claim_actor_identity(system, lifecycle_record):
    endpoint = f"/api/documents/{lifecycle_record['id']}"
    assert system['client'].post(endpoint + '/revoke', json={'reason': 'Test', 'revoked_by': 'admin'}, headers=CONFIRM).status_code == 422
    assert system['client'].post(endpoint + '/restore', json={'actor_id': 'admin'}, headers=CONFIRM).status_code == 422
    # Matching Origin is accepted, but it still does not authenticate an actor.
    assert system['client'].post(endpoint + '/revoke', json={'reason': 'Test'}, headers={**CONFIRM, 'Origin': 'http://testserver'}).status_code == 200
    assert lifecycle_events(system, lifecycle_record['id'])[0].actor_id is None


def test_revoked_default_list_counts_filter_and_seven_column_export(system, lifecycle_record):
    import openpyxl
    record = lifecycle_record
    query = {'q': record['snapshot']['ho_ten']}
    assert system['client'].get('/api/documents', params=query).json()['active_count'] == 1
    assert revoke(system, record).status_code == 200
    default = system['client'].get('/api/documents', params=query).json()
    assert default['documents'] == [] and default['active_count'] == 0 and default['total'] == 0
    for state in ('revoked', 'all'):
        listed = system['client'].get('/api/documents', params={**query, 'state': state}).json()
        assert [doc['id'] for doc in listed['documents']] == [record['id']]
        assert listed['active_count'] == 0 and listed['total'] == 1
    assert system['client'].get('/api/documents?state=invalid').status_code == 422
    exported = system['client'].get('/api/export.xlsx', params={**query, 'state': 'all'})
    workbook = openpyxl.load_workbook(BytesIO(exported.content))
    workbook.active = workbook.sheetnames.index('Điều chuyển')
    assert workbook.active.max_column == 9 and workbook.active.max_row == 1
    from app.excel import TRANSFER_HEADERS
    assert [cell.value for cell in workbook.active[1]] == TRANSFER_HEADERS  # v0.6.5: 9 columns incl. EMAIL
    workbook.close()


def test_revoked_document_cannot_patch_or_overwrite_lifecycle_fields(system, lifecycle_record):
    assert revoke(system, lifecycle_record).status_code == 200
    endpoint = f"/api/documents/{lifecycle_record['id']}"
    response = system['client'].patch(endpoint, json={'ho_ten': 'Không được đổi'})
    assert response.status_code == 409
    assert system['client'].patch(endpoint, json={'revoked_at': None}).status_code == 422
    assert system['client'].get(endpoint).json()['document']['ho_ten'] == lifecycle_record['snapshot']['ho_ten']


def test_restore_keeps_audit_history_and_reenables_patch_excel(system, lifecycle_record):
    import openpyxl
    assert revoke(system, lifecycle_record).status_code == 200
    endpoint = f"/api/documents/{lifecycle_record['id']}"
    response = system['client'].post(endpoint + '/restore', json={}, headers=CONFIRM)
    assert response.status_code == 200
    restored = response.json()['document']
    assert restored['revoked_at'] is None and restored['revoked_reason'] is None and restored['revoked_by'] is None
    assert restored['status'] == lifecycle_record['snapshot']['status']
    assert [event.action for event in lifecycle_events(system, lifecycle_record['id'])] == ['revoke', 'restore']
    assert system['client'].post(endpoint + '/restore', json={}, headers=CONFIRM).status_code == 409
    assert len(lifecycle_events(system, lifecycle_record['id'])) == 2
    fields = {key: restored[key] for key in system['main'].FIELDS}
    patched = system['client'].patch(endpoint, json=fields)
    assert patched.status_code == 200
    assert len(patched.json()['document']['lifecycle_history']) == 2
    exported = system['client'].get('/api/export.xlsx', params={'q': restored['ho_ten']})
    workbook = openpyxl.load_workbook(BytesIO(exported.content))
    workbook.active = workbook.sheetnames.index('Điều chuyển')
    assert workbook.active.max_column == 9 and workbook.active.max_row == 2
    assert workbook.active['H2'].value == '0901234567' and workbook.active['H2'].data_type == 's'
    from datetime import datetime
    assert workbook.active['G2'].value == datetime(2026, 11, 23)
    workbook.close()
    assert revoke(system, lifecycle_record, 'Lần thu hồi sau').status_code == 200
    assert len(lifecycle_events(system, lifecycle_record['id'])) == 3
    detail = system['client'].get(endpoint).json()['document']
    assert len(detail['lifecycle_history']) == 3


def test_duplicate_after_revoke_never_restores_or_runs_ocr(system, lifecycle_record, monkeypatch):
    from sqlalchemy import func, select
    assert revoke(system, lifecycle_record).status_code == 200
    def unexpected_ocr(_image):
        pytest.fail('Duplicate must not invoke OCR')
    monkeypatch.setattr(system['main'], 'ocr_image', unexpected_ocr)
    response = system['client'].post('/api/documents', files={'file': ('repeat.png', lifecycle_record['raw'], 'image/png')})
    assert response.status_code == 201
    assert response.json()['duplicate'] is True
    assert response.json()['document']['id'] == lifecycle_record['id']
    assert response.json()['document']['revoked_at'] is not None
    with system['db'].SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(system['db'].Document).where(
            system['db'].Document.sha256 == lifecycle_record['snapshot']['sha256'])) == 1
    assert len(lifecycle_events(system, lifecycle_record['id'])) == 1
    assert system['client'].get(f"/api/documents/{lifecycle_record['id']}/image").content == lifecycle_record['raw']


@pytest.mark.parametrize('action', ['revoke', 'restore'])
def test_lifecycle_audit_and_state_roll_back_together(system, lifecycle_record, monkeypatch, action):
    from sqlalchemy.orm import Session
    from sqlalchemy.exc import SQLAlchemyError
    def fail_commit(session):
        session.flush()
        raise SQLAlchemyError('Synthetic lifecycle commit failure')
    if action == 'restore':
        assert revoke(system, lifecycle_record).status_code == 200
    with monkeypatch.context() as patch:
        patch.setattr(Session, 'commit', fail_commit)
        with pytest.raises(SQLAlchemyError):
            if action == 'revoke':
                revoke(system, lifecycle_record)
            else:
                system['client'].post(f"/api/documents/{lifecycle_record['id']}/restore", json={}, headers=CONFIRM)
    current = system['client'].get(f"/api/documents/{lifecycle_record['id']}").json()['document']
    assert bool(current['revoked_at']) == (action == 'restore')
    assert len(lifecycle_events(system, lifecycle_record['id'])) == (1 if action == 'restore' else 0)


def test_revoke_refresh_failure_after_commit_retry_does_not_duplicate_audit(system, lifecycle_record, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    from sqlalchemy.orm import Session
    def failed_refresh(*_args, **_kwargs):
        raise SQLAlchemyError('Synthetic lifecycle refresh failure')
    with monkeypatch.context() as patch:
        patch.setattr(Session, 'refresh', failed_refresh)
        with pytest.raises(SQLAlchemyError):
            revoke(system, lifecycle_record)
    assert revoke(system, lifecycle_record).status_code == 409
    assert len(lifecycle_events(system, lifecycle_record['id'])) == 1
    assert system['client'].get(f"/api/documents/{lifecycle_record['id']}/image").content == lifecycle_record['raw']


def test_concurrent_revoke_creates_only_one_event(system, lifecycle_record):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: revoke(system, lifecycle_record), range(2)))
    assert sorted(response.status_code for response in results) == [200, 409]
    assert len(lifecycle_events(system, lifecycle_record['id'])) == 1


@pytest.mark.parametrize('inject_failure', [False, True])
def test_additive_migration_preserves_populated_legacy_schema_and_is_atomic(system, lifecycle_record, inject_failure):
    from sqlalchemy import Column, MetaData, Table, create_engine, event, inspect, select, text
    from app.schema_migrations import initialize_schema
    schema = 'migration_test_' + uuid4().hex
    # Isolated schema inside the verified private test database, never production.
    with system['db'].engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    isolated = create_engine(system['url'], connect_args={'options': f'-csearch_path={schema}'})
    legacy_metadata = MetaData()
    lifecycle_columns = {'revoked_at', 'revoked_reason', 'revoked_by'}
    legacy = Table('documents', legacy_metadata, *[
        Column(column.name, column.type, primary_key=column.primary_key, nullable=column.nullable)
        for column in system['db'].Document.__table__.columns if column.name not in lifecycle_columns
    ])
    before = {key: value for key, value in lifecycle_record['snapshot'].items() if key not in lifecycle_columns}
    try:
        with isolated.begin() as connection:
            legacy_metadata.create_all(connection)
            connection.execute(legacy.insert().values(**before))
        def fail_migration(_conn, _cursor, statement, *_args):
            if statement.startswith('INSERT INTO ocr_schema_migrations'):
                raise RuntimeError('Synthetic migration failure')
        if inject_failure:
            event.listen(isolated, 'before_cursor_execute', fail_migration)
            with pytest.raises(RuntimeError, match='Synthetic migration failure'):
                initialize_schema(isolated, system['db'].Base.metadata)
            event.remove(isolated, 'before_cursor_execute', fail_migration)
            assert lifecycle_columns.isdisjoint({column['name'] for column in inspect(isolated).get_columns('documents')})
            assert not inspect(isolated).has_table('document_lifecycle_events')
        initialize_schema(isolated, system['db'].Base.metadata)
        initialize_schema(isolated, system['db'].Base.metadata)  # Idempotent upgrade.
        columns = {column['name']: column for column in inspect(isolated).get_columns('documents')}
        assert columns['revoked_at']['type'].timezone and columns['revoked_at']['nullable']
        assert inspect(isolated).has_table('document_lifecycle_events')
        with isolated.connect() as connection:
            assert dict(connection.execute(select(legacy)).one()._mapping) == before
            assert connection.scalar(text('SELECT count(*) FROM ocr_schema_migrations')) == 12
            assert inspect(isolated).has_table('document_permanent_deletions')
            assert inspect(isolated).has_table('document_deletion_batches')
            assert connection.execute(text('SELECT revoked_at, revoked_reason, revoked_by FROM documents')).one() == (None, None, None)
        assert (system['root'] / lifecycle_record['snapshot']['image_path']).read_bytes() == lifecycle_record['raw']
    finally:
        isolated.dispose()  # Preserve isolated schemas/data; no DROP or cleanup.


@pytest.mark.parametrize('source,expected_type,expected_keys', [
    ('CHÀO MỪNG NHÂN SỰ MỚI\nANH: Trần Minh Kiểm Thử\nChức vụ: Kỹ sư QA - QC\nNgày gia nhập Tân Minh Nhân: 20/11/2026\nNgày sinh: 01/01/1990\nPhone: 0900000000',
     'NEW_EMPLOYEE', {'ho_ten', 'chuc_vu', 'ngay_gia_nhap', 'ngay_sinh', 'chuyen_nganh', 'kinh_nghiem', 'cong_trinh_hien_tai', 'ngay_bat_dau_cong_tac', 'so_dien_thoai'}),
    ('BIÊN BẢN KHÁC\nHọ tên: Người Giả Lập\nPhone: 0900000000', 'UNKNOWN', set()),
])
def test_typed_upload_real_storage_database_with_deterministic_ocr(system, synthetic_image, monkeypatch, source, expected_type, expected_keys):
    from app.ocr import OCRResult
    from sqlalchemy import select
    from datetime import date
    monkeypatch.setattr(system['main'], 'ocr_image', lambda image: OCRResult(source, 95, [], 'vie+eng', 3, .1, 1))
    raw = synthetic_image + b'typed-' + uuid4().hex.encode()
    client = system['client']
    data = client.post('/api/documents', files={'file':('typed.png', raw, 'image/png')}).json()['document']
    assert data['document_type'] == expected_type
    assert set(data['extracted_data']) == expected_keys
    assert data['document_id'] == data['id'] and 'email' not in data['extracted_data']
    assert client.get(f"/api/documents/{data['id']}/image").content == raw
    assert data['processing_metrics']['ocr_passes'] == 1
    with system['db'].SessionLocal() as session:
        record = session.get(system['db'].Document, UUID(data['id']))
        assert not record.article1_text and not record.so_dien_thoai
        assert '0900000000' not in record.raw_text and '1990' not in record.raw_text
        assert record.ngay_dieu_chuyen is None
        if expected_type == 'NEW_EMPLOYEE':
            assert record.ngay_gia_nhap == date(2026, 11, 20)
    if expected_type == 'NEW_EMPLOYEE':
        # A text-only stub has no geometry: image path must require review,
        # rather than trusting fabricated whole-page name/title evidence.
        assert data['status'] == 'REVIEW'
        assert data['ho_ten'] is None and data['chuc_vu'] is None
        # v0.6.6: the contact phone is an editable employee field, kept as text (leading zero).
        phone = client.patch(f"/api/documents/{data['id']}", json={'so_dien_thoai':'0900 000 000'})
        assert phone.status_code == 200 and phone.json()['document']['so_dien_thoai'] == '0900 000 000'
        data = phone.json()['document']
        assert client.patch(f"/api/documents/{data['id']}", json={'email':'x@example.invalid'}).status_code == 422
        saved = client.patch(f"/api/documents/{data['id']}", json={**data['extracted_data'],'ho_ten':'Nhân Sự Kiểm Thử','chuc_vu':'Kỹ sư QA - QC','grade':{'cap_bac':'4A','confirm':'manual'}})
        assert saved.status_code == 200 and saved.json()['document']['status'] == 'VERIFIED'
        assert client.post(f"/api/documents/{data['id']}/classify", json={'document_type':'TRANSFER_DECISION'}, headers=CONFIRM).status_code == 409
    else:
        assert data['review_required'] and data['classification_status'] == 'REVIEW'
        assert client.patch(f"/api/documents/{data['id']}", json={'ho_ten':'Không suy đoán'}).status_code == 409
        endpoint = f"/api/documents/{data['id']}/classify"
        assert client.post(endpoint, json={'document_type':'NEW_EMPLOYEE'}).status_code == 403
        assert client.post(endpoint, json={'document_type':'NEW_EMPLOYEE','actor_id':'admin'}, headers=CONFIRM).status_code == 422
        confirmed = client.post(endpoint, json={'document_type':'NEW_EMPLOYEE'}, headers=CONFIRM)
        assert confirmed.status_code == 200
        assert confirmed.json()['document']['classification']['method'] == 'manual'
        assert confirmed.json()['document']['classification']['confidence'] is None
        assert confirmed.json()['document']['status'] == 'REVIEW'  # Not enough fields.
    assert revoke(system, {'id':data['id']}).status_code == 200
    duplicate = client.post('/api/documents', files={'file':('repeat.png', raw, 'image/png')}).json()
    assert duplicate['duplicate'] and duplicate['document']['revoked_at']
    assert duplicate['document']['document_type'] == ('NEW_EMPLOYEE' if expected_type == 'UNKNOWN' else expected_type)


def test_typed_pagination_statistics_and_export_review_exclusion(system, lifecycle_record):
    import openpyxl
    client = system['client']
    stats = client.get('/api/statistics').json()
    from sqlalchemy import func, select
    with system['db'].SessionLocal() as session:
        assert stats['total'] == session.scalar(select(func.count()).select_from(system['db'].Document))
        assert stats['revoked'] == session.scalar(select(func.count()).select_from(system['db'].Document).where(system['db'].Document.revoked_at.is_not(None)))
    first = client.get('/api/documents?state=all&document_type=TRANSFER_DECISION&limit=1').json()
    second = client.get('/api/documents?state=all&document_type=TRANSFER_DECISION&limit=1&offset=1').json()
    assert first['documents'][0]['id'] != second['documents'][0]['id']
    assert all(x['document_type'] == 'TRANSFER_DECISION' for x in first['documents'] + second['documents'])
    workbook = openpyxl.load_workbook(BytesIO(client.get('/api/export.xlsx').content))
    assert workbook.sheetnames == ['Bổ nhiệm', 'Điều chuyển', 'Nhân viên mới', 'Kiêm nhiệm']
    assert workbook['Bổ nhiệm']['A1'].value == 'STT' and workbook['Bổ nhiệm'].max_column == 8
    assert workbook['Điều chuyển'].max_column == 9 and workbook['Nhân viên mới'].max_column == 11
    workbook.close()


def test_appointment_edit_filters_export_and_lifecycle(system, synthetic_image, monkeypatch):
    from datetime import datetime
    from openpyxl import load_workbook
    from app.ocr import OCRResult
    from app.excel import APPOINTMENT_HEADERS
    content = ('Số: 0518/QĐ-TST\nĐà Nẵng, ngày 01 tháng 11 năm 2026\nQUYẾT ĐỊNH\nVề việc bổ nhiệm\n'
               'Điều 1. Bổ nhiệm bà Nhân Sự Thử, là Kỹ sư, nay giữ chức vụ Trưởng nhóm kể từ ngày 02/11/2026.\n'
               'Cấp bậc: 3B\nSĐT: 0901234567\nĐiều 2. Thi hành.')
    monkeypatch.setattr(system['main'], 'ocr_image', lambda _: OCRResult(content, 95, [], 'vie+eng', 3, .1, 1))
    raw = synthetic_image + b'test-appointment-' + uuid4().hex.encode()
    client = system['client']
    upload = lambda: client.post('/api/documents', files={'file': ('appointment-test.png', raw, 'image/png')})
    response = upload()
    assert response.status_code == 201, response.text
    doc = response.json()['document']
    target = f"/api/documents/{doc['id']}"
    assert doc['document_type'] == 'APPOINTMENT_DECISION'
    assert (doc['chuc_vu_cu'], doc['chuc_vu_moi'], doc['cap_bac']) == ('Kỹ sư', 'Trưởng nhóm', '3B')
    assert 'so_quyet_dinh' not in doc and 'so_quyet_dinh' not in doc['extracted_data']
    from app.appointment_extractor import LEGACY_NUMBER_WARNING
    with system['db'].SessionLocal() as session:
        legacy = session.get(system['db'].Document, UUID(doc['id']))
        legacy.so_quyet_dinh = '0518/QĐ-TST'
        legacy.warnings = [LEGACY_NUMBER_WARNING]
        session.commit()
    assert not client.get(target).json()['document']['warnings']
    assert client.patch(target, json={'so_quyet_dinh': 'No longer accepted'}).status_code == 422
    assert client.patch(target, json={'ngay_ky': '2026-11-31'}).status_code == 422
    assert client.patch(target, json={'chuc_vu': 'Không đúng loại hồ sơ'}).status_code == 422
    assert client.patch(target, json={'cap_bac': '9Z'}).status_code == 422
    saved = client.patch(target, json={'ngay_ky': '2026-11-03', 'ngay_hieu_luc': '2026-11-04'}).json()['document']
    assert saved['status'] == 'VERIFIED' and saved['ngay_ky'] != saved['ngay_hieu_luc']
    with system['db'].SessionLocal() as session:
        assert session.get(system['db'].Document, UUID(doc['id'])).so_quyet_dinh == '0518/QĐ-TST'
    appointment = '/api/documents?document_type=APPOINTMENT_DECISION'
    assert client.get(appointment).json()['documents'][0]['id'] == doc['id']
    with_file = client.get('/api/export.xlsx').content
    with BytesIO(with_file) as stream:
        workbook = load_workbook(stream)
        sheet = workbook['Bổ nhiệm']
        assert list(next(sheet.values)) == APPOINTMENT_HEADERS and sheet.max_column == 8
        assert sheet['F2'].value == datetime(2026, 11, 3) and sheet['G2'].value == datetime(2026, 11, 4)
        assert sheet['H2'].data_type == 's' and sheet['H2'].value == '0901234567'
        assert sheet['E2'].value == 'Cấp 3B'
        workbook.close()
    assert revoke(system, doc).status_code == 200
    assert client.get(appointment).json()['total'] == 0
    rejected = upload().json()
    assert rejected['duplicate'] and rejected['document']['revoked_at']
    assert client.get(appointment + '&state=revoked').json()['documents'][0]['id'] == doc['id']
    assert client.patch(target, json={'chuc_vu_moi': 'Thay đổi bị chặn'}).status_code == 409
    assert client.get(target + '/image').content == raw
    workbook = load_workbook(BytesIO(client.get('/api/export.xlsx').content))
    assert workbook['Bổ nhiệm'].max_row == 1
    workbook.close()
    assert client.post(target + '/restore', json={}, headers=CONFIRM).status_code == 200
    assert client.get(appointment + '&state=all').json()['active_count'] == 1
    revoked = revoke(system, doc).json()['document']
    assert permanent_request(system, doc['id'], revoked['revoked_at']).status_code == 200
    assert client.get(target + '/image').status_code == 404


def test_upload_receipt_and_hash_lookup_recover_saved_record_without_ocr(system, synthetic_image, monkeypatch):
    from app.ocr import OCRResult
    from app.upload_receipts import upload_status
    upload_id = uuid4()
    raw = synthetic_image + b'upload-receipt-' + upload_id.hex.encode()
    files = {'file': ('receipt.png', raw, 'image/png')}
    client = system['client']
    observed = []

    def recognize(_):
        observed.append(upload_status(upload_id)['stage'])
        return OCRResult('Văn bản chưa phân loại', 90, [], 'vie+eng', 3, .1, 1)

    monkeypatch.setattr(system['main'], 'ocr_image', recognize)
    assert client.get(f'/api/uploads/{upload_id}').json() == {'stage': 'UNKNOWN'}
    assert client.post('/api/uploads/lookup', files=files).json() == {'document_id': None}
    response = client.post('/api/documents', files=files, headers={'X-OCR-Upload-Id': upload_id.hex})
    assert response.status_code == 201
    document = response.json()['document']
    assert observed == ['PROCESSING']
    assert client.get(f'/api/uploads/{upload_id}').json() == {
        'stage': 'SAVED', 'document_id': document['id'], 'duplicate': False}
    assert document['document_type'] == 'UNKNOWN' and document['status'] == 'REVIEW'
    assert client.post('/api/uploads/lookup', files=files).json() == {'document_id': document['id']}
    retry = client.post('/api/documents', files=files).json()
    assert retry['duplicate'] and retry['document']['id'] == document['id']
    assert observed == ['PROCESSING']


def test_migration_two_preserves_v1_fields_and_audit_backfills_only_evidence(system, lifecycle_record):
    from sqlalchemy import Column, MetaData, Table, create_engine, text, select
    from app.schema_migrations import initialize_schema
    from app.db import Base, Document
    schema = 'migration_v2_' + uuid4().hex
    with system['db'].engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    isolated = create_engine(system['url'], connect_args={'options':f'-csearch_path={schema}'})
    added = {'document_type','classification_status','classification_json','processing_metrics','ngay_gia_nhap'}
    metadata = MetaData()
    legacy = Table('documents', metadata, *[Column(c.name,c.type,primary_key=c.primary_key,nullable=c.nullable) for c in Document.__table__.columns if c.name not in added])
    values = {k:v for k,v in lifecycle_record['snapshot'].items() if k not in added}
    try:
        with isolated.begin() as conn:
            metadata.create_all(conn)
            conn.execute(legacy.insert().values(**values))
            unknown = {**values, 'id':uuid4(), 'sha256':uuid4().hex*2, 'image_path':'test-unreferenced-only', 'status':'REVIEW', 'article1_text':'', 'raw_text':'không rõ loại'}
            conn.execute(legacy.insert().values(**unknown))
            conn.execute(text('CREATE TABLE ocr_schema_migrations(version INTEGER PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)'))
            conn.execute(text('INSERT INTO ocr_schema_migrations(version) VALUES(1)'))
        initialize_schema(isolated, Base.metadata)
        initialize_schema(isolated, Base.metadata)
        with isolated.connect() as conn:
            assert dict(conn.execute(select(legacy).where(legacy.c.id == values['id'])).one()._mapping) == values
            assert conn.execute(text('SELECT document_type,classification_status FROM documents WHERE id=:id'), {'id':values['id']}).one() == ('TRANSFER_DECISION','CONFIRMED')
            assert conn.execute(text('SELECT document_type,classification_status FROM documents WHERE id=:id'), {'id':unknown['id']}).one() == ('UNKNOWN','REVIEW')
            assert conn.scalar(text('SELECT count(*) FROM ocr_schema_migrations')) == 12
            # Migration 7 adds nullable Kiêm nhiệm columns without touching legacy rows.
            assert conn.execute(text('SELECT chuc_vu_kiem_nhiem, cong_trinh_kiem_nhiem FROM documents WHERE id=:id'), {'id':values['id']}).one() == (None, None)
            # Migration 10 adds nullable employee biography columns; nothing is backfilled.
            assert conn.execute(text('SELECT ngay_sinh, chuyen_nganh, kinh_nghiem, ngay_bat_dau_cong_tac FROM documents WHERE id=:id'), {'id':values['id']}).one() == (None, None, None, None)
    finally:
        isolated.dispose()


def test_employee_grade_confirmation_audit_edit_reconfirm_and_export(system, synthetic_image, monkeypatch):
    from app.ocr import OCRResult
    from sqlalchemy import select
    import openpyxl
    source='CHÀO MỪNG NHÂN SỰ MỚI\nANH: Nhân Sự Giả Lập\nChức vụ: Chỉ huy trưởng\nNgày gia nhập: 27/11/2026'
    monkeypatch.setattr(system['main'], 'ocr_image', lambda image: OCRResult(source, 95, [], 'vie+eng', 3, .1, 1))
    raw=synthetic_image+b'grade-'+uuid4().hex.encode()
    client=system['client']
    row=client.post('/api/documents', files={'file':('grade-test.png',raw,'image/png')}).json()['document']
    endpoint='/api/documents/'+row['id']
    assert row['grade_status']=='REVIEW' and row['cap_bac'] is None
    baseline={'ho_ten':'__GRADE_TEST__','chuc_vu':'Chỉ huy trưởng','ngay_gia_nhap':'2026-11-27'}
    draft=client.patch(endpoint,json=baseline).json()['document']
    assert draft['grade_status']=='SUGGESTED' and draft['cap_bac']=='2D' and draft['status']=='REVIEW'
    assert draft['review_required']
    book=openpyxl.load_workbook(BytesIO(client.get('/api/export.xlsx?q=__GRADE_TEST__').content))
    assert book['Nhân viên mới'].max_row==1
    book.close()
    for forbidden in ({'grade_status':'CONFIRMED'},{'grade_source':'MANUAL'},{'grade':{'cap_bac':'2D','confirm':'manual','grade_status':'CONFIRMED'}},{'grade':{'cap_bac':'0','confirm':'manual'}},{'grade':{'cap_bac':'6','confirm':'suggestion'}}):
        assert client.patch(endpoint,json=forbidden).status_code==422
    confirmed=client.patch(endpoint,json={'grade':{'cap_bac':'2D','confirm':'suggestion'}}).json()['document']
    assert confirmed['grade_status']=='CONFIRMED' and confirmed['status']=='VERIFIED'
    assert not confirmed['review_required']
    book=openpyxl.load_workbook(BytesIO(client.get('/api/export.xlsx?q=__GRADE_TEST__').content))
    assert book['Nhân viên mới'].max_column==11 and book['Nhân viên mới']['E2'].value=='Cấp 2D'
    book.close()
    manual=client.patch(endpoint,json={'grade':{'cap_bac':'3B','confirm':'manual'}}).json()['document']
    assert manual['grade_source']=='MANUAL' and manual['cap_bac']=='3B'
    changed=client.patch(endpoint,json={'chuc_vu':'Chuyên viên QA - QC'}).json()['document']
    assert changed['cap_bac']=='3B' and changed['grade_status']=='REVIEW' and changed['status']=='REVIEW'
    assert client.patch(endpoint,json={'grade':{'cap_bac':'3B','confirm':'manual'}}).json()['document']['grade_status']=='CONFIRMED'
    detail=client.get(endpoint).json()['document']
    assert len(detail['grade_history'])==5 and all(e['actor_id'] is None for e in detail['grade_history'])
    with system['db'].SessionLocal() as session:
        stored=session.get(system['db'].Document,UUID(row['id']))
        before=(stored.sha256,stored.image_path,stored.ocr_json,stored.raw_text)
    assert client.post(endpoint+'/revoke',json={'reason':'Private test'},headers=CONFIRM).status_code==200
    assert client.patch(endpoint,json={'grade':{'cap_bac':'6','confirm':'manual'}}).status_code==409
    duplicate=client.post('/api/documents',files={'file':('dup.png',raw,'image/png')}).json()
    assert duplicate['duplicate'] and duplicate['document']['revoked_at'] and duplicate['document']['cap_bac']=='3B'
    with system['db'].SessionLocal() as session:
        stored=session.get(system['db'].Document,UUID(row['id']))
        assert before==(stored.sha256,stored.image_path,stored.ocr_json,stored.raw_text)
    assert client.get(endpoint+'/image').content==raw


def test_employee_biography_stored_editable_optional_and_exported_in_eleven_columns(system, synthetic_image, monkeypatch):
    import openpyxl
    from app.new_employee_extractor import EmployeeOutput
    from app.ocr import OCRResult

    name = '__BIO_' + uuid4().hex[:8] + '__'
    source = f'CHÀO MỪNG NHÂN SỰ MỚI\nANH: {name}\nChức vụ: Chỉ huy trưởng'
    monkeypatch.setattr(system['main'], 'ocr_image', lambda image: OCRResult(source, 95, [], 'vie+eng', 3, .1, 1))
    fields = {'ho_ten': name, 'chuc_vu': 'Chỉ huy trưởng', 'ngay_gia_nhap': None, 'ngay_sinh': '1987-02-20',
              'chuyen_nganh': None, 'kinh_nghiem': None, 'cong_trinh_hien_tai': 'Dự án Giả Lập - 2026',
              'ngay_bat_dau_cong_tac': '2026-11-23', 'so_dien_thoai': '0900000000'}
    extracted = EmployeeOutput(fields, ['Ngày gia nhập chưa rõ.'], 'REVIEW', source)
    evidence = {'region': {'bbox': [0, 0, 200, 90], 'is_verified': True}, 'roi_ocr_passes': 2, 'roi_ms': 10,
                'field_review': {'ngay_gia_nhap': True, 'cong_trinh_hien_tai': True}}
    monkeypatch.setattr('app.employee_roi_ocr.extract_employee_image', lambda image, general: (extracted, evidence))
    raw = synthetic_image + b'bio-' + uuid4().hex.encode()
    client = system['client']
    row = client.post('/api/documents', files={'file': ('bio.png', raw, 'image/png')}).json()['document']
    endpoint = '/api/documents/' + row['id']
    # Stored as read: "từ ngày" stays a work-start date, the joining date stays empty.
    assert row['ngay_gia_nhap'] is None and row['ngay_bat_dau_cong_tac'] == '2026-11-23'
    assert row['ngay_sinh'] == '1987-02-20' and row['so_dien_thoai'] == '0900000000'
    assert row['cong_trinh_hien_tai'] == 'Dự án Giả Lập - 2026' and row['chuyen_nganh'] is None
    assert row['employee_information']['field_review']['cong_trinh_hien_tai'] is True
    with system['db'].SessionLocal() as session:
        stored = session.get(system['db'].Document, UUID(row['id']))
        assert stored.ngay_sinh.isoformat() == '1987-02-20' and stored.ngay_bat_dau_cong_tac.isoformat() == '2026-11-23'
    assert client.patch(endpoint, json={'ngay_sinh': '1987-02-31'}).status_code == 422
    assert client.patch(endpoint, json={'kinh_nghiem': 'x' * 101}).status_code == 422
    edited = client.patch(endpoint, json={'ngay_gia_nhap': '2026-11-23', 'chuyen_nganh': 'Kỹ thuật Giả Lập',
                                          'so_dien_thoai': '0900 000 001'}).json()['document']
    assert edited['chuyen_nganh'] == 'Kỹ thuật Giả Lập' and edited['so_dien_thoai'] == '0900 000 001'
    # Biography fields are optional: only the three core fields and the grade gate approval.
    approved = client.patch(endpoint, json={'kinh_nghiem': '', 'verify': True, 'grade': {'cap_bac': '2D', 'confirm': 'manual'}}).json()['document']
    assert approved['status'] == 'VERIFIED' and approved['kinh_nghiem'] in (None, '')
    book = openpyxl.load_workbook(BytesIO(client.get('/api/export.xlsx?q=' + name).content))
    sheet = book['Nhân viên mới']
    assert sheet.max_column == 11 and sheet.max_row == 2
    from datetime import datetime
    # v0.6.7: biography columns after the original five; independent dates, phone as text, empty stays empty.
    values = [c.value if c.value != '' else None for c in sheet[2]][1:]  # empty text cells read back as ''
    assert values == [name, 'Chỉ huy trưởng', datetime(2026, 11, 23), 'Cấp 2D', datetime(1987, 2, 20),
                      'Kỹ thuật Giả Lập', None, 'Dự án Giả Lập - 2026', datetime(2026, 11, 23), '0900 000 001']
    assert sheet['K2'].data_type == 's' and sheet['F2'].number_format == sheet['J2'].number_format == 'dd/mm/yyyy'
    book.close()


@pytest.mark.parametrize('title,code', [('Nhân viên QA - QC', '5'), ('Chỉ huy phó cơ điện', '3A')])
def test_reviewed_ocr_title_suggestion_survives_duplicate_without_export(system, synthetic_image, monkeypatch, title, code):
    import openpyxl
    from app.new_employee_extractor import EmployeeOutput
    from app.ocr import OCRResult

    name = '__GRADE_REVIEW_' + code + '__'
    source = f'CHÀO MỪNG NHÂN SỰ MỚI\nANH: {name}\nChức vụ: {title}\nNgày gia nhập: 27/11/2026'
    recognized = OCRResult(source, 95, [], 'vie+eng', 3, .1, 1)
    monkeypatch.setattr(system['main'], 'ocr_image', lambda image: recognized)
    warnings = ['Cần đối chiếu chức vụ với ảnh gốc.']
    extracted = EmployeeOutput({'ho_ten': name, 'chuc_vu': title, 'ngay_gia_nhap': '2026-11-27'}, warnings, 'REVIEW', source)
    region = {'bbox': [0, 0, 200, 90], 'is_verified': True}
    evidence = {'region': region, 'field_review': {'chuc_vu': True}, 'roi_ocr_passes': 2, 'roi_ms': 10}
    monkeypatch.setattr('app.employee_roi_ocr.extract_employee_image', lambda image, general: (extracted, evidence))
    raw = synthetic_image + b'grade-ocr-review-' + uuid4().hex.encode()
    client = system['client']
    data = client.post('/api/documents', files={'file': ('review-grade.png', raw, 'image/png')}).json()
    row = data['document']
    assert data['duplicate'] is False and row['review_required'] and row['ocr_status'] == 'REVIEW'
    assert row['grade_status'] == 'SUGGESTED' and row['grade_suggestion']['cap_bac'] == code
    assert row['grade_suggestion']['title_review_required'] is True
    assert row['employee_information']['field_review']['chuc_vu'] is True

    duplicate = client.post('/api/documents', files={'file': ('review-duplicate.png', raw, 'image/png')}).json()
    assert duplicate['duplicate'] is True and duplicate['document']['id'] == row['id']
    assert duplicate['document']['grade_suggestion'] == row['grade_suggestion']
    book = openpyxl.load_workbook(BytesIO(client.get('/api/export.xlsx', params={'q': name}).content))
    assert book['Nhân viên mới'].max_row == 1
    book.close()


@pytest.mark.parametrize('title,expected', [('Chỉ huy trưởng','2D'),('Chuyên viên chính QS','3B'),('Nhân viên giám sát','5'),('Nhân viên QA - QC','5'),('Chỉ huy phó cơ điện','3A'),('Kỹ sư',None)])
def test_grade_preview_is_not_confirmation_or_persistence(system,title,expected):
    response=system['client'].post('/api/employee-grade/suggest',json={'chuc_vu':title})
    assert response.status_code==200
    result=response.json()
    assert result['cap_bac']==expected and result['grade_status']!='CONFIRMED'


def test_html_cache_busting_and_assets_load_as_a_single_release(system):
    import re
    client=system['client']
    page=client.get('/')
    assert page.status_code==200 and page.headers['cache-control']=='no-store'
    assets=re.findall(r'(?:href|src)="(/static/(?:style\.css|app\.js)\?v=([a-f0-9]{16}))"',page.text)
    assert len(assets)==2 and assets[0][1]==assets[1][1]==page.headers['x-ocr-assets']
    for path,_ in assets:
        response=client.get(path)
        assert response.status_code==200 and len(response.content)>1000
    from html.parser import HTMLParser
    class Audit(HTMLParser):
        def __init__(self):super().__init__();self.ids=[];self.steps=[]
        def handle_starttag(self,tag,attrs):
            data=dict(attrs)
            if 'id' in data:self.ids.append(data['id'])
            if 'data-step' in data:self.steps.append(data['data-step'])
    audit=Audit();audit.feed(page.text)
    assert len(audit.ids)==len(set(audit.ids)) and audit.steps==['01','02','03','04']


def test_inconsistent_legacy_record_response_requires_classification_without_mutating_db(system,lifecycle_record):
    with system['db'].SessionLocal() as session:
        record=session.get(system['db'].Document,UUID(lifecycle_record['id']))
        record.document_type='UNKNOWN'
        # Deliberately inconsistent in memory only. No session commit.
        response=system['main'].as_record(record)
        assert response['status']=='VERIFIED'  # Preserve old persisted status contract.
        assert response['extraction_status']=='NOT_RUN' and response['review_required']
        assert response['workflow_status']=='CLASSIFICATION_REVIEW'
        assert response['extracted_data']=={} and 'ho_ten' not in response
        assert record.status=='VERIFIED'
        session.rollback()
    detail=system['client'].get('/api/documents/'+lifecycle_record['id']).json()['document']
    assert detail['document_type']=='TRANSFER_DECISION' and detail['persistence_status']=='SAVED'


def test_real_welcome_roi_ocr_crop_endpoint_and_original_immutability(system):
    from PIL import Image,ImageDraw,ImageFont
    font=ImageFont.truetype(os.environ.get('OCR_TEST_FONT',r'C:\Windows\Fonts\arial.ttf'),36)
    image=Image.new('RGB',(1600,1000),'#087daf');draw=ImageDraw.Draw(image)
    draw.text((40,50),'CHÀO MỪNG NHÂN SỰ MỚI',font=font,fill='white')
    draw.text((40,200),'Ngày sinh: 01/01/1990',font=font,fill='white')
    draw.text((40,280),'Ngày gia nhập: 20/11/2026',font=font,fill='white')
    draw.rounded_rectangle((30,550,1540,820),radius=18,outline='yellow',width=5)
    draw.text((65,590),'ANH: NHÂN SỰ KIỂM THỬ',font=font,fill='white')
    draw.text((65,690),'CHỨC VỤ: NHÂN VIÊN GIÁM SÁT',font=font,fill='white')
    draw.text((40,860),'VĂN BẢN NGOÀI KHUNG KHÔNG THUỘC CHỨC VỤ',font=font,fill='white')
    stream=BytesIO();image.save(stream,format='PNG');image.close();raw=stream.getvalue()
    client=system['client']
    response=client.post('/api/documents',files={'file':('synthetic-welcome-box.png',raw,'image/png')})
    assert response.status_code==201
    document=response.json()['document'];identifier=document['id']
    assert document['document_type']=='NEW_EMPLOYEE'
    assert set(document['extracted_data'])=={'ho_ten', 'chuc_vu', 'ngay_gia_nhap', 'ngay_sinh', 'chuyen_nganh', 'kinh_nghiem', 'cong_trinh_hien_tai', 'ngay_bat_dau_cong_tac', 'so_dien_thoai'}
    # The birth date is read into its own field and never becomes the joining date; nothing else is invented.
    assert document['ngay_sinh']=='1990-01-01'
    assert not any(document['extracted_data'][k] for k in ('chuyen_nganh','kinh_nghiem','cong_trinh_hien_tai','ngay_bat_dau_cong_tac','so_dien_thoai'))
    from app.document_classifier import fold
    assert document['ho_ten'] and fold(document['chuc_vu'])=='nhan vien giam sat'
    if document['chuc_vu']!='Nhân viên giám sát':
        assert document['status']=='REVIEW' and document['employee_information']['field_review']['chuc_vu']
    assert document['ngay_gia_nhap']=='2026-11-20'
    evidence=document['employee_information']
    from app.employee_roi_ocr import VERSION
    assert evidence['region']['is_verified'] and evidence['version']==VERSION
    assert 'candidates' not in evidence  # Do not expose unnecessary raw evidence.
    with system['db'].SessionLocal() as session:
        stored=session.get(system['db'].Document,UUID(identifier))
        before=(stored.sha256,stored.image_path,stored.ocr_json)
        candidates=stored.ocr_json['employee_information']['candidates']
        l,t,r,b=evidence['region']['bbox']
        assert all(l<=c['bbox'][0]<c['bbox'][2]<=r and t<=c['bbox'][1]<c['bbox'][3]<=b for c in candidates)
    files_before={p.relative_to(system['root']) for p in system['root'].rglob('*') if p.is_file()}
    crop=client.get(document['information_box_url'])
    assert crop.status_code==200 and crop.headers['cache-control']=='private, no-store'
    with Image.open(BytesIO(crop.content)) as preview:assert preview.size==(r-l,b-t)
    assert client.get(f'/api/documents/{identifier}/image').content==raw
    assert files_before=={p.relative_to(system['root']) for p in system['root'].rglob('*') if p.is_file()}
    with system['db'].SessionLocal() as session:
        stored=session.get(system['db'].Document,UUID(identifier))
        assert (stored.sha256,stored.image_path,stored.ocr_json)==before
    assert client.get(f'/api/documents/{uuid4()}/information-box').status_code==404


DELETE_CONFIRM = {'Origin': 'http://testserver', 'X-OCR-Action': 'permanent-delete',
                  'Sec-Fetch-Site': 'same-origin'}


def permanent_request(system, doc_id, revoked_at, phrase='XÓA VĨNH VIỄN', headers=DELETE_CONFIRM):
    return system['client'].request('DELETE', f'/api/documents/{doc_id}/permanent',
                                    json={'confirmation': phrase, 'revoked_at': revoked_at}, headers=headers)


def test_anonymous_lan_session_can_delete_without_claiming_identity(system, lifecycle_record):
    from fastapi.testclient import TestClient

    doc = revoke(system, lifecycle_record).json()['document']
    origin = 'http://192.168.2.188:8001'
    client = TestClient(system['main'].app, base_url=origin, client=('192.168.2.123', 50400))
    headers = {**DELETE_CONFIRM, 'Origin': origin}
    listing = client.get('/api/documents?state=revoked').json()
    assert listing['permissions']['permanent_delete'] is True
    assert doc['id'] in {row['id'] for row in listing['documents']}
    endpoint = f"/api/documents/{doc['id']}/permanent"
    body = {'confirmation': 'XÓA VĨNH VIỄN', 'revoked_at': doc['revoked_at']}
    assert client.request('DELETE', endpoint, json={**body, 'actor_id': 'ADMIN'}, headers=headers).status_code == 422
    result = client.request('DELETE', endpoint, json=body, headers=headers)
    assert result.status_code == 200 and result.json()['cleanup_status'] == 'DELETED'
    assert client.get(f"/api/permanent-deletions/{doc['id']}").json() == result.json()
    with system['db'].SessionLocal() as session:
        job = session.get(system['db'].DocumentPermanentDeletion, UUID(doc['id']))
        assert job.actor_id == 'ANONYMOUS_LAN'


def test_delete_only_revoked_exact_confirmation_and_revocation_revision(system, lifecycle_record):
    from datetime import datetime, timezone
    client = system['client']
    doc_id = lifecycle_record['id']
    assert permanent_request(system, doc_id, datetime.now(timezone.utc).isoformat()).status_code == 409
    doc = revoke(system, lifecycle_record).json()['document']
    assert permanent_request(system, doc_id, doc['revoked_at'], 'Xóa').status_code == 422
    assert permanent_request(system, doc_id, doc['revoked_at'], headers={}).status_code == 403
    assert permanent_request(system, doc_id, doc['revoked_at'], headers={
        **DELETE_CONFIRM, 'Origin': 'https://another.invalid'}).status_code == 403
    assert permanent_request(system, doc_id, doc['revoked_at'], headers={
        **DELETE_CONFIRM, 'Sec-Fetch-Site': 'cross-site'}).status_code == 403
    assert client.post(f'/api/documents/{doc_id}/restore', json={}, headers=CONFIRM).status_code == 200
    assert permanent_request(system, doc_id, doc['revoked_at']).status_code == 409
    latest = revoke(system, lifecycle_record).json()['document']
    assert latest['revoked_at'] != doc['revoked_at']
    assert permanent_request(system, doc_id, doc['revoked_at']).status_code == 409
    assert permanent_request(system, uuid4(), doc['revoked_at']).status_code == 404


def test_delete_clears_only_target_original_grade_and_lifecycle_and_retains_minimal_receipt(
        system, lifecycle_record, uploaded):
    from sqlalchemy import select
    client, db = system['client'], system['db']
    other = client.get(f"/api/documents/{uploaded['id']}/image").content
    doc = revoke(system, lifecycle_record).json()['document']
    path = system['root'] / lifecycle_record['snapshot']['image_path']
    with db.SessionLocal.begin() as session:
        session.add(db.DocumentGradeEvent(document_id=UUID(doc['id']), previous={'title': 'old'}, current={'title': 'new'}))
    listing = client.get('/api/documents?state=revoked')
    assert listing.json()['permissions']['permanent_delete'] is True
    assert listing.headers['cache-control'] == 'private, no-store'

    result = permanent_request(system, doc['id'], doc['revoked_at'])
    assert result.status_code == 200 and result.json()['cleanup_status'] == 'DELETED'
    assert not path.exists()
    for suffix in ('', '/image'):
        assert client.get(f"/api/documents/{doc['id']}{suffix}").status_code == 404
    assert client.post(f"/api/documents/{doc['id']}/restore", json={}, headers=CONFIRM).status_code == 404
    assert permanent_request(system, doc['id'], doc['revoked_at']).status_code == 404
    assert client.post(f"/api/permanent-deletions/{doc['id']}/retry", headers=DELETE_CONFIRM).json() == result.json()
    assert client.get(f"/api/documents/{uploaded['id']}/image").content == other
    assert doc['id'] not in {row['id'] for row in client.get('/api/documents?state=revoked').json()['documents']}
    with db.SessionLocal() as session:
        ident = UUID(doc['id'])
        job = session.get(db.DocumentPermanentDeletion, ident)
        assert job.actor_id == 'ANONYMOUS_LAN' and job.deleted_at.tzinfo
        assert job.image_path is None and job.sha256 is None and job.last_error is None
        assert session.scalar(select(db.DocumentGradeEvent.id).where(db.DocumentGradeEvent.document_id == ident)) is None
        assert session.scalar(select(db.DocumentLifecycleEvent.id).where(db.DocumentLifecycleEvent.document_id == ident)) is None


@pytest.mark.parametrize('reupload', [False, True])
def test_delete_pending_filesystem_error_is_retryable_and_protects_new_reference(
        system, lifecycle_record, monkeypatch, reupload):
    from app import permanent_delete
    from app.ocr import OCRResult
    client = system['client']
    doc = revoke(system, lifecycle_record).json()['document']
    path = system['root'] / lifecycle_record['snapshot']['image_path']
    def fail(*args):
        raise PermissionError('synthetic filesystem failure')
    with monkeypatch.context() as patch:
        patch.setattr(permanent_delete, 'remove_unreferenced_original', fail)
        result = permanent_request(system, doc['id'], doc['revoked_at'])
    assert result.status_code == 202 and result.json()['cleanup_error'] == 'FILESYSTEM_ERROR'
    assert path.read_bytes() == lifecycle_record['raw']
    assert client.get(f"/api/documents/{doc['id']}").status_code == 404
    status_url = f"/api/permanent-deletions/{doc['id']}"
    assert client.get(status_url).json()['cleanup_status'] == 'PENDING'
    if reupload:
        monkeypatch.setattr(system['main'], 'ocr_image', lambda _: OCRResult('', None, [], 'vie', 3, 0, 1))
        upload = client.post('/api/documents', files={'file': ('retry.png', lifecycle_record['raw'], 'image/png')})
        assert upload.status_code == 201 and upload.json()['duplicate'] is False
        new_doc = upload.json()['document']
        assert new_doc['id'] != doc['id'] and not new_doc['revoked_at']
    retry = client.post(status_url + '/retry', headers=DELETE_CONFIRM)
    assert retry.status_code == 200
    assert retry.json()['cleanup_status'] == ('RETAINED_SHARED' if reupload else 'DELETED')
    assert path.exists() is reupload
    if reupload:
        assert client.get(new_doc['image_url']).content == lifecycle_record['raw']


def test_delete_rollback_keeps_document_children_and_original(system, lifecycle_record):
    from sqlalchemy import event
    doc = revoke(system, lifecycle_record).json()['document']
    db = system['db']
    def inject_error(session, *_):
        if any(isinstance(record, db.Document) for record in session.deleted):
            raise RuntimeError('simulated delete transaction failure')
    event.listen(db.SessionLocal.class_, 'before_flush', inject_error)
    try:
        with pytest.raises(RuntimeError, match='simulated delete transaction failure'):
            permanent_request(system, doc['id'], doc['revoked_at'])
    finally:
        event.remove(db.SessionLocal.class_, 'before_flush', inject_error)
    with db.SessionLocal() as session:
        ident = UUID(doc['id'])
        assert session.get(db.Document, ident).revoked_at
        assert session.get(db.DocumentPermanentDeletion, ident) is None
    assert [record.action for record in lifecycle_events(system, doc['id'])] == ['revoke']
    assert system['client'].get(doc['image_url']).content == lifecycle_record['raw']


@pytest.mark.parametrize('first_action,second_action,second_code', [
    ('delete', 'restore', 404), ('restore', 'delete', 409), ('delete', 'delete', 404),
])
def test_concurrent_permanent_delete_and_restore_serialize(
        system, lifecycle_record, first_action, second_action, second_code):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from sqlalchemy import event
    doc = revoke(system, lifecycle_record).json()['document']
    db = system['db']
    locked, release, second_attempted = Event(), Event(), Event()

    def before(_conn, _cursor, statement, *_):
        if locked.is_set() and 'FROM documents' in statement and 'FOR UPDATE' in statement:
            second_attempted.set()

    def after(_conn, _cursor, statement, *_):
        if 'FROM documents' in statement and 'FOR UPDATE' in statement and not locked.is_set():
            locked.set()
            assert release.wait(10)

    def send(action):
        if action == 'delete':
            return permanent_request(system, doc['id'], doc['revoked_at'])
        return system['client'].post(f"/api/documents/{doc['id']}/restore", json={}, headers=CONFIRM)

    event.listen(db.engine, 'before_cursor_execute', before)
    event.listen(db.engine, 'after_cursor_execute', after)
    try:
        with ThreadPoolExecutor(2) as pool:
            one = pool.submit(send, first_action)
            try:
                assert locked.wait(8)
                two = pool.submit(send, second_action)
                assert second_attempted.wait(8)
                assert not two.done()
            finally:
                release.set()
            assert one.result(timeout=10).status_code == 200
            assert two.result(timeout=10).status_code == second_code
    finally:
        event.remove(db.engine, 'before_cursor_execute', before)
        event.remove(db.engine, 'after_cursor_execute', after)


def test_cleanup_serializes_with_concurrent_upload_of_same_original(
        system, lifecycle_record, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from sqlalchemy import event
    from app import permanent_delete
    from app.ocr import OCRResult

    doc = revoke(system, lifecycle_record).json()['document']
    client, engine = system['client'], system['db'].engine
    cleanup_locked, release, upload_attempted = Event(), Event(), Event()
    remove_original = permanent_delete.remove_unreferenced_original

    def pause_before_unlink(*args):
        cleanup_locked.set()
        assert release.wait(10)
        return remove_original(*args)

    def observe_upload_lock(_conn, _cursor, statement, *_):
        if cleanup_locked.is_set() and 'pg_advisory_xact_lock' in statement:
            upload_attempted.set()

    monkeypatch.setattr(permanent_delete, 'remove_unreferenced_original', pause_before_unlink)
    monkeypatch.setattr(system['main'], 'ocr_image', lambda _: OCRResult('', None, [], 'vie', 3, 0, 1))
    event.listen(engine, 'before_cursor_execute', observe_upload_lock)
    try:
        with ThreadPoolExecutor(2) as pool:
            deletion = pool.submit(permanent_request, system, doc['id'], doc['revoked_at'])
            try:
                assert cleanup_locked.wait(8)
                upload = pool.submit(client.post, '/api/documents', files={
                    'file': ('concurrent.png', lifecycle_record['raw'], 'image/png')})
                assert upload_attempted.wait(8)
                assert not upload.done()
            finally:
                release.set()
            removed = deletion.result(timeout=10)
            attached = upload.result(timeout=10)
    finally:
        event.remove(engine, 'before_cursor_execute', observe_upload_lock)
    assert removed.status_code == 200 and removed.json()['cleanup_status'] == 'DELETED'
    assert attached.status_code == 201 and attached.json()['duplicate'] is False
    new_doc = attached.json()['document']
    assert new_doc['id'] != doc['id'] and new_doc['revoked_at'] is None
    assert client.get(new_doc['image_url']).content == lifecycle_record['raw']


BATCH_API = '/api/permanent-deletions/batches'


def batch_preview(system, records):
    return system['client'].post(BATCH_API + '/preview', headers=DELETE_CONFIRM, json={'items': [
        {'id': row['id'], 'revoked_at': row['revoked_at']} for row in records]})


def batch_commit(system, batch, confirmation='XÓA VĨNH VIỄN'):
    return system['client'].post(f"{BATCH_API}/{batch['batch_id']}/commit", headers=DELETE_CONFIRM,
                                 json={'confirmation': confirmation})


def test_bulk_filter_freezes_uuids_and_commits_only_confirmed_selection(system, synthetic_image):
    marker = 'batch-' + uuid4().hex
    client = system['client']
    first, second, active = [make_lifecycle_record(system, synthetic_image, marker + suffix)
                             for suffix in ('A', 'B', 'active')]
    for row in (first, second):
        assert revoke(system, row).status_code == 200
    scope = {'match': {'q': marker, 'document_type': 'TRANSFER_DECISION'}}
    assert client.post(BATCH_API + '/preview', json=scope).status_code == 403
    preview = client.post(BATCH_API + '/preview', json=scope, headers=DELETE_CONFIRM)
    assert preview.status_code == 200
    batch = preview.json()
    assert set(batch['document_ids']) == {first['id'], second['id']}
    assert batch['count'] == batch['estimated_images'] == 2
    late = make_lifecycle_record(system, synthetic_image, marker + 'late')
    assert revoke(system, late).status_code == 200
    assert batch_commit(system, batch, 'Xóa').status_code == 422
    for row in (first, second):
        assert client.get(f"/api/documents/{row['id']}/image").content == row['raw']

    committed = batch_commit(system, batch)
    assert committed.status_code == 200
    result = committed.json()
    assert (result['deleted'], result['failed'], result['pending']) == (2, 0, 0)
    assert {item['document_id'] for item in result['results']} == {first['id'], second['id']}
    assert batch_commit(system, batch).json() == result
    assert client.get(f"{BATCH_API}/{batch['batch_id']}").json() == result
    for row in (first, second):
        assert not (system['root'] / row['snapshot']['image_path']).exists()
        assert client.get(f"/api/documents/{row['id']}").status_code == 404
    for row in (active, late):
        assert client.get(f"/api/documents/{row['id']}/image").content == row['raw']


@pytest.mark.parametrize('change', ['active', 'restored', 'revoked_again', 'deleted'])
def test_bulk_rejects_whole_batch_when_a_revision_is_wrong(system, synthetic_image, change):
    client = system['client']
    fixture, peer = [make_lifecycle_record(system, synthetic_image) for _ in range(2)]
    second = revoke(system, peer).json()['document']
    if change == 'active':
        assert batch_preview(system, [{'id': fixture['id'], 'revoked_at': second['revoked_at']}, second]).status_code == 409
    else:
        first = revoke(system, fixture).json()['document']
        endpoint = f"/api/documents/{first['id']}"
        batch = batch_preview(system, [first, second]).json()
        if change == 'deleted':
            assert permanent_request(system, first['id'], first['revoked_at']).status_code == 200
        else:
            assert client.post(endpoint + '/restore', json={}, headers=CONFIRM).status_code == 200
            if change == 'revoked_again':
                assert revoke(system, fixture).status_code == 200
        assert batch_commit(system, batch).status_code == 409
    assert client.get(second['image_url']).content == peer['raw']
    assert [entry.action for entry in lifecycle_events(system, second['id'])] == ['revoke']
    assert client.get('/api/permanent-deletions/' + second['id']).status_code == 404


def test_bulk_retry_reports_pending_and_keeps_referenced_image(system, synthetic_image, monkeypatch):
    from app import permanent_delete
    from app.ocr import OCRResult
    client = system['client']
    first, second = [make_lifecycle_record(system, synthetic_image) for _ in range(2)]
    records = [revoke(system, row).json()['document'] for row in (first, second)]
    batch = batch_preview(system, records).json()
    monkeypatch.setattr(permanent_delete, 'CLEANUP_BUDGET_SECONDS', 0)
    pending = batch_commit(system, batch)
    assert pending.status_code == 202 and pending.json()['pending'] == pending.json()['deleted'] == 2
    monkeypatch.setattr(system['main'], 'ocr_image', lambda _: OCRResult('', None, [], 'vie', 3, 0, 1))
    reupload = client.post('/api/documents', files={'file': ('shared.png', first['raw'], 'image/png')})
    attached = reupload.json()['document']
    assert reupload.status_code == 201 and attached['id'] != first['id']
    for row, expected in ((first, 'RETAINED_SHARED'), (second, 'DELETED')):
        retry = client.post(f"/api/permanent-deletions/{row['id']}/retry", headers=DELETE_CONFIRM)
        assert retry.status_code == 200 and retry.json()['cleanup_status'] == expected
    latest = client.get(f"{BATCH_API}/{batch['batch_id']}").json()
    assert latest['pending'] == 0 and batch_commit(system, batch).json() == latest
    assert client.get(attached['image_url']).content == first['raw']


def test_bulk_previews_are_bounded_distinct_and_expire(system, lifecycle_record):
    from datetime import datetime, timezone
    client, db = system['client'], system['db']
    rev = revoke(system, lifecycle_record).json()['document']
    assert batch_preview(system, []).status_code == 422
    assert batch_preview(system, [rev, rev]).status_code == 422
    assert batch_preview(system, [rev] * 101).status_code == 422
    batch = batch_preview(system, [rev]).json()
    with db.SessionLocal.begin() as session:
        session.get(db.DocumentDeletionBatch, UUID(batch['batch_id'])).expires_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
    assert batch_commit(system, batch).status_code == 410
    assert client.get(rev['image_url']).content == lifecycle_record['raw']


def test_bulk_rolls_back_each_record_and_keeps_receipts_empty_on_failure(system, synthetic_image):
    from sqlalchemy import event
    client, db = system['client'], system['db']
    records = [revoke(system, make_lifecycle_record(system, synthetic_image)).json()['document'] for _ in range(2)]
    batch = batch_preview(system, records).json()

    def stop_flush(session, *_):
        if sum(isinstance(row, db.Document) for row in session.deleted) == 2:
            raise RuntimeError('synthetic batch rollback')

    event.listen(db.SessionLocal.class_, 'before_flush', stop_flush)
    try:
        with pytest.raises(RuntimeError, match='synthetic batch rollback'):
            batch_commit(system, batch)
    finally:
        event.remove(db.SessionLocal.class_, 'before_flush', stop_flush)
    for row in records:
        assert client.get(row['image_url']).status_code == 200
        assert len(lifecycle_events(system, row['id'])) == 1
        assert client.get('/api/permanent-deletions/' + row['id']).status_code == 404
    assert client.get(f"{BATCH_API}/{batch['batch_id']}").status_code == 404


@pytest.mark.parametrize('first_action,second_action,second_status', [
    ('commit', 'restore', 404), ('restore', 'commit', 409), ('commit', 'commit', 200),
])
def test_bulk_transaction_serializes_with_restore_and_replay(
        system, lifecycle_record, first_action, second_action, second_status):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from sqlalchemy import event
    document = revoke(system, lifecycle_record).json()['document']
    batch = batch_preview(system, [document]).json()
    engine = system['db'].engine
    locked, started, release = Event(), Event(), Event()

    def before(_connection, _cursor, statement, *_):
        if locked.is_set() and 'FOR UPDATE' in statement:
            started.set()

    def after(_connection, _cursor, statement, *_):
        if 'FROM documents' in statement and 'FOR UPDATE' in statement and not locked.is_set():
            locked.set()
            assert release.wait(8)

    def send(action):
        if action == 'commit':
            return batch_commit(system, batch)
        return system['client'].post(f"/api/documents/{document['id']}/restore", json={}, headers=CONFIRM)

    event.listen(engine, 'before_cursor_execute', before)
    event.listen(engine, 'after_cursor_execute', after)
    try:
        with ThreadPoolExecutor(2) as pool:
            one = pool.submit(send, first_action)
            try:
                assert locked.wait(8)
                two = pool.submit(send, second_action)
                assert started.wait(8)
                assert not two.done()
            finally:
                release.set()
            assert one.result(timeout=10).status_code == 200
            assert two.result(timeout=10).status_code in ({200, 202} if second_status == 200 else {second_status})
    finally:
        event.remove(engine, 'before_cursor_execute', before)
        event.remove(engine, 'after_cursor_execute', after)


def test_export_summary_and_batch_grade_confirmation(system, synthetic_image, monkeypatch):
    from app.ocr import OCRResult
    import openpyxl
    source = 'CHÀO MỪNG NHÂN SỰ MỚI\nANH: Nhân Sự Giả Lập\nChức vụ: Chỉ huy trưởng\nNgày gia nhập: 27/11/2026'
    monkeypatch.setattr(system['main'], 'ocr_image', lambda image: OCRResult(source, 95, [], 'vie+eng', 3, .1, 1))
    client = system['client']
    marker = '__BATCH_GRADE_' + uuid4().hex[:8] + '__'
    ids = []
    for index, values in enumerate(({'ho_ten': marker + 'A', 'chuc_vu': 'Chỉ huy trưởng', 'ngay_gia_nhap': '2026-11-27'},
                                    {'ho_ten': marker + 'B', 'chuc_vu': 'Chỉ huy trưởng', 'ngay_gia_nhap': ''})):
        raw = synthetic_image + b'batch-grade-' + uuid4().hex.encode()
        row = client.post('/api/documents', files={'file': (f'batch-{index}.png', raw, 'image/png')}).json()['document']
        draft = client.patch('/api/documents/' + row['id'], json=values).json()['document']
        assert draft['grade_status'] == 'SUGGESTED' and draft['cap_bac'] == '2D'
        ids.append(row['id'])
    summary = client.get('/api/export/summary?q=' + marker).json()
    assert summary['exported'] == 0 and summary['types']['NEW_EMPLOYEE']['reasons'] == {'GRADE_REVIEW': 2}
    endpoint = '/api/employee-grade/confirm-batch'
    items = [{'id': ids[0], 'cap_bac': '2D'}, {'id': ids[1], 'cap_bac': '2D'}]
    assert client.post(endpoint, json={'items': items}).status_code == 403
    assert client.post(endpoint, json={'items': [items[0], items[0]]}, headers=CONFIRM).status_code == 422
    stale = client.post(endpoint, json={'items': [{'id': ids[0], 'cap_bac': '6'}]}, headers=CONFIRM).json()
    assert stale['confirmed'] == 0 and not stale['results'][0]['ok']
    result = client.post(endpoint, json={'items': items}, headers=CONFIRM).json()
    assert result['confirmed'] == 1
    assert result['results'][0]['ok'] and result['results'][0]['document']['grade_status'] == 'CONFIRMED'
    assert result['results'][0]['document']['status'] == 'VERIFIED'
    assert not result['results'][1]['ok'] and 'ngày gia nhập' in result['results'][1]['detail']
    again = client.post(endpoint, json={'items': [items[0]]}, headers=CONFIRM).json()
    assert again['confirmed'] == 0
    detail = client.get('/api/documents/' + ids[0]).json()['document']
    assert detail['grade_history'][0]['current']['grade_status'] == 'CONFIRMED'  # newest first
    summary = client.get('/api/export/summary?q=' + marker).json()
    assert summary['exported'] == 1 and summary['types']['NEW_EMPLOYEE']['reasons'] == {'GRADE_REVIEW': 1}
    response = client.get('/api/export.xlsx?q=' + marker)
    book = openpyxl.load_workbook(BytesIO(response.content))
    assert book.active.title == 'Nhân viên mới' and book['Nhân viên mới'].max_row == 2
    assert book['Nhân viên mới']['E2'].value == 'Cấp 2D'
    book.close()
    for document_id in ids:
        assert client.post(f'/api/documents/{document_id}/revoke', json={'reason': 'Private test'}, headers=CONFIRM).status_code == 200


def test_accent_insensitive_search_and_light_history_payload(system, lifecycle_record):
    client = system['client']
    marker = 'Kiểm Thử Tìm Kiếm ' + uuid4().hex[:6]
    document_id = lifecycle_record['id']
    assert client.patch('/api/documents/' + document_id, json={'ho_ten': 'Nguyễn Văn ' + marker}).status_code == 200
    from app.search import fold_accents
    for query in (fold_accents(marker), fold_accents(marker).upper(), marker, 'NGUYEN VAN ' + fold_accents(marker)):
        found = client.get('/api/documents', params={'q': query, 'state': 'all'}).json()['documents']
        assert [row['id'] for row in found] == [document_id], query
    row = client.get('/api/documents', params={'q': fold_accents(marker), 'state': 'all'}).json()['documents'][0]
    for omitted in system['main'].LIST_OMITTED:
        assert omitted not in row
    assert row['ho_ten'].endswith(marker) and 'extracted_data' in row and 'classification' in row
    detail = client.get('/api/documents/' + document_id).json()['document']
    assert 'raw_text' in detail and 'article1_text' in detail and 'processing_metrics' in detail


def test_ocr_waits_for_a_slot_and_bounds_the_queue(system, monkeypatch):
    from threading import BoundedSemaphore, Timer
    from fastapi import HTTPException
    main = system['main']
    slots = BoundedSemaphore(1)
    monkeypatch.setattr(main, 'OCR_SLOTS', slots)
    monkeypatch.setattr(main, 'OCR_QUEUE_WAIT_SECONDS', 5)
    upload_id = uuid4()
    slots.acquire()
    Timer(0.3, slots.release).start()
    main.acquire_ocr_slot(upload_id)                     # waits instead of failing at once
    assert main.upload_status(upload_id)['stage'] == 'QUEUED'
    monkeypatch.setattr(main, 'OCR_QUEUE_WAIT_SECONDS', 0.2)
    with pytest.raises(HTTPException) as busy:
        main.acquire_ocr_slot(None)                      # slot still held: times out
    assert busy.value.status_code == 503
    monkeypatch.setattr(main, 'OCR_MAX_WAITING', 0)
    with pytest.raises(HTTPException):
        main.acquire_ocr_slot(None)                      # queue full: immediate 503
    slots.release()


def test_review_filter_matches_export_rules_including_nulls(system, synthetic_image):
    from datetime import date
    from app.excel import export_exclusion
    client = system['client']
    marker = 'Duyet' + uuid4().hex[:8]
    variants = [
        {},                                                                      # exportable transfer
        {'status': 'REVIEW'},
        {'classification_status': 'REVIEW', 'document_type': 'UNKNOWN'},
        {'document_type': 'NEW_EMPLOYEE', 'grade_status': None, 'cap_bac': None, 'ngay_gia_nhap': date(2026, 11, 27)},
        {'document_type': 'NEW_EMPLOYEE', 'grade_status': 'CONFIRMED', 'cap_bac': '2D', 'grade_source': 'MANUAL', 'ngay_gia_nhap': date(2026, 11, 27)},
        {'document_type': 'APPOINTMENT_DECISION', 'cap_bac': '3A', 'chuc_vu_moi': 'Trưởng phòng',
         'ngay_ky': date(2026, 11, 1), 'ngay_hieu_luc': date(2026, 11, 2)},
        {'document_type': 'APPOINTMENT_DECISION', 'cap_bac': '3A', 'chuc_vu_moi': None,
         'ngay_ky': date(2026, 11, 1), 'ngay_hieu_luc': None},
        # Since v0.5.8 a missing signing date alone does not block export.
        {'document_type': 'APPOINTMENT_DECISION', 'cap_bac': '3A', 'chuc_vu_moi': 'Trưởng phòng',
         'ngay_ky': None, 'ngay_hieu_luc': date(2026, 11, 2)},
    ]
    ids = []
    for index, changes in enumerate(variants):
        made = make_lifecycle_record(system, synthetic_image, name=f'{marker} {index}')
        with system['db'].SessionLocal() as session:
            record = session.get(system['db'].Document, UUID(made['id']))
            for key, value in changes.items():
                setattr(record, key, value)
            session.commit()
        ids.append(made['id'])
    listing = client.get('/api/documents', params={'q': marker, 'limit': 1000}).json()
    expected = {row['id'] for row in listing['documents']
                if export_exclusion({**row, 'revoked_at': None}) is not None}
    pending = client.get('/api/documents', params={'q': marker, 'review': 'true', 'limit': 1000}).json()
    assert {row['id'] for row in pending['documents']} == expected
    assert pending['pending_total'] == len(expected) == 4
    assert sum(listing['pending_counts'].values()) == listing['pending_total'] == 4
    summary = client.get('/api/export/summary', params={'q': marker}).json()
    assert summary['exported'] == len(variants) - 4
    for document_id in ids:
        assert client.post(f'/api/documents/{document_id}/revoke', json={'reason': 'Private test'}, headers=CONFIRM).status_code == 200
    after = client.get('/api/documents', params={'q': marker, 'review': 'true'}).json()
    assert after['total'] == 0 and after['pending_total'] == 0


def test_appointment_signing_region_is_read_only_review_aid(system, synthetic_image, monkeypatch):
    from app.ocr import OCRResult
    content = ('Số: 1808 /QĐ-TST Đà Nẵng, ngày2Š tháng AA năm 2026\nQUYẾT ĐỊNH\nVề việc bổ nhiệm\n'
               'Điều 1. Bổ nhiệm bà Nhân Sự Thử, là Kỹ sư, nay giữ chức vụ Trưởng nhóm kể từ ngày 02/12/2026.\n'
               'Cấp bậc: 3B\nĐiều 2. Thi hành.')
    words, position = [], 0
    for row, line in enumerate(content.split('\n')):
        left = 40
        for token in line.split(' '):
            start = content.index(token, position)
            words.append({'text': token, 'confidence': 90.0, 'start': start, 'end': start + len(token),
                          'left': left, 'top': 30 + row * 60, 'width': len(token) * 14, 'height': 30})
            left += len(token) * 14 + 12
            position = start + len(token)
    calls = []
    def fake_ocr(image):
        calls.append(image.size)
        return OCRResult(content, 90, words, 'vie+eng', 3, .1, 1)
    monkeypatch.setattr(system['main'], 'ocr_image', fake_ocr)
    client = system['client']
    raw = synthetic_image + b'test-signing-' + uuid4().hex.encode()
    doc = client.post('/api/documents', files={'file': ('signing-test.png', raw, 'image/png')}).json()['document']
    target = f"/api/documents/{doc['id']}"
    # Handwritten digits are not read; the signing date is optional (v0.5.8).
    assert doc['document_type'] == 'APPOINTMENT_DECISION' and doc['status'] == 'SUCCESS'
    assert doc['ngay_ky'] is None and doc['ngay_hieu_luc'] == '2026-12-02' and not doc['warnings']
    stored = client.get(target + '/signing-region').json()
    assert stored['source'] == 'stored' and stored['region']['image_size'] == [1900, 1050]
    l, t, r, b = stored['region']['bbox']
    assert 0 <= l < r <= 1900 and 0 <= t < 30 < 60 < b <= 1050
    # A record from before v0.5.7 has no stored location: it is located in memory
    # from the stored original, and nothing about the record changes.
    with system['db'].SessionLocal() as session:
        record = session.get(system['db'].Document, UUID(doc['id']))
        record.ocr_json = {k: v for k, v in record.ocr_json.items() if k != 'signing_region'}
        session.commit()
    before = client.get(target).json()['document']
    calls.clear()
    legacy = client.get(target + '/signing-region').json()
    assert legacy == {'region': stored['region'], 'source': 'located'} and calls == [(1900, 1050)]
    assert client.get(target + '/signing-region').json()['source'] == 'located' and len(calls) == 1
    after = client.get(target).json()['document']
    assert {k: after[k] for k in ('status', 'ngay_ky', 'ngay_hieu_luc', 'warnings')} == \
           {k: before[k] for k in ('status', 'ngay_ky', 'ngay_hieu_luc', 'warnings')}
    with system['db'].SessionLocal() as session:
        assert 'signing_region' not in session.get(system['db'].Document, UUID(doc['id'])).ocr_json
    # A record saved before v0.5.8 keeps its stored warning and REVIEW status;
    # the outdated signing warning is hidden, the record still needs a save.
    from app.appointment_extractor import LEGACY_SIGNING_WARNING
    with system['db'].SessionLocal() as session:
        legacy_record = session.get(system['db'].Document, UUID(doc['id']))
        legacy_record.warnings, legacy_record.status = [LEGACY_SIGNING_WARNING], 'REVIEW'
        session.commit()
    shown = client.get(target).json()['document']
    assert shown['warnings'] == [] and shown['status'] == 'REVIEW'
    confirmed = client.patch(target, json={'ho_ten': shown['ho_ten']}).json()['document']
    assert confirmed['status'] == 'VERIFIED' and confirmed['ngay_ky'] is None
    workbook = client.get('/api/export.xlsx').content
    from openpyxl import load_workbook
    from io import BytesIO
    rows = [row for row in load_workbook(BytesIO(workbook))['Bổ nhiệm'].iter_rows(min_row=2, values_only=True) if row[1] == shown['ho_ten'] and row[6] and row[6].date().isoformat() == '2026-12-02']
    assert len(rows) == 1 and rows[0][5] == rows[0][6]
    # The reviewer types the signing date; the effective date is kept separately.
    saved = client.patch(target, json={'ngay_ky': '2026-11-28'}).json()['document']
    assert (saved['ngay_ky'], saved['ngay_hieu_luc']) == ('2026-11-28', '2026-12-02')
    assert client.get(f'/api/documents/{uuid4()}/signing-region').status_code == 404


def test_concurrent_appointment_end_to_end_on_postgresql(system, synthetic_image, monkeypatch):
    """Kiêm nhiệm: classify, extract, REVIEW, search, edit, export, lifecycle, delete."""
    import openpyxl
    from datetime import datetime
    from app.ocr import OCRResult
    from app.concurrent_extractor import REVIEW_WARNING
    marker = ''.join(chr(ord('a') + int(c, 16)) for c in uuid4().hex[:6])  # letters only: names have no digits
    name = f'Kiều Kiêm Thử {marker.capitalize()}'
    content = (f'Số: 1800 /QĐ-TST Đà Nẵng, ngày 30 tháng 11 năm 2026\nQUYẾT ĐỊNH\n'
               f'Về việc kiêm nhiệm công tác đối với ông {name}\nQUYẾT ĐỊNH:\n'
               f'Điều 1. Ông {name}, sinh ngày 01/02/1990, là Chỉ huy trưởng tại công trình Dự Án Hiện Tại – 2025, '
               f'nay kiêm Chỉ huy phó tại công trình Dự Án Kiêm Nhiệm – Đa Nang kể từ ngày 30/11/2026.\n'
               f'SĐT: 0905 123 456\nEmail: test@example.invalid\n'
               f'Điều 2. Ông {name} nhận nhiệm vụ.\nĐiều 3. Thi hành.')
    monkeypatch.setattr(system['main'], 'ocr_image', lambda _: OCRResult(content, 95, [], 'vie+eng', 3, .1, 1))
    client = system['client']
    raw = synthetic_image + b'test-concurrent-' + marker.encode()
    upload = lambda data, filename='kiem-nhiem.png': client.post('/api/documents', files={'file': (filename, data, 'image/png')})
    response = upload(raw)
    assert response.status_code == 201, response.text
    doc = response.json()['document']
    target = f"/api/documents/{doc['id']}"
    assert (doc['document_type'], doc['classification_status'], doc['status']) == ('CONCURRENT_APPOINTMENT_DECISION', 'CONFIRMED', 'REVIEW')
    assert (doc['ho_ten'], doc['chuc_vu'], doc['chuc_vu_kiem_nhiem']) == (name, 'Chỉ huy trưởng', 'Chỉ huy phó')
    assert (doc['cong_trinh_hien_tai'], doc['cong_trinh_kiem_nhiem']) == ('Dự Án Hiện Tại – 2025', 'Dự Án Kiêm Nhiệm – Đa Nang')
    assert (doc['ngay_hieu_luc'], doc['so_dien_thoai'], doc['email']) == ('2026-11-30', '0905123456', 'test@example.invalid')
    # Email: shown in its own field, validated on save, never in raw/article text.
    assert client.patch(target, json={'email': 'not-an-email'}).status_code == 422
    assert client.patch(target, json={'ho_ten': 'x@y.vn'}).status_code == 422
    assert REVIEW_WARNING in doc['warnings'] and '@' not in client.get(target).json()['document']['raw_text']
    assert 'cap_bac' not in doc['extracted_data'] and 'cong_trinh_dieu_chuyen' not in doc['extracted_data']
    # SHA-256 duplicate returns the same record without OCR or a second row.
    duplicate = upload(raw, 'kiem-nhiem-copy.png').json()
    assert duplicate['duplicate'] and duplicate['document']['id'] == doc['id']
    # Tab filter + accent-insensitive search + review queue + export summary.
    kind = 'CONCURRENT_APPOINTMENT_DECISION'
    listing = client.get('/api/documents', params={'document_type': kind, 'q': f'kieu kiem thu {marker}'}).json()
    assert [row['id'] for row in listing['documents']] == [doc['id']]
    assert client.get('/api/documents', params={'document_type': kind, 'q': 'du an kiem nhiem'}).json()['total'] >= 1
    pending = client.get('/api/documents', params={'q': marker, 'review': 'true'}).json()
    assert pending['pending_counts'].get(kind) == 1 and pending['documents'][0]['id'] == doc['id']
    summary = client.get('/api/export/summary', params={'q': marker}).json()
    assert summary['types'][kind] == {'exported': 0, 'excluded': 1, 'reasons': {'OCR_REVIEW': 1}}
    assert client.get('/api/statistics').json()['concurrent'] >= 1
    # Fields of other types are refused; the reviewer corrects and saves.
    assert client.patch(target, json={'cong_trinh_dieu_chuyen': 'X'}).status_code == 422
    assert client.patch(target, json={'cap_bac': '3A'}).status_code == 422
    saved = client.patch(target, json={'cong_trinh_kiem_nhiem': 'Dự Án Kiêm Nhiệm – Đà Nẵng'}).json()['document']
    assert saved['status'] == 'VERIFIED' and saved['chuc_vu'] == 'Chỉ huy trưởng' and saved['chuc_vu_kiem_nhiem'] == 'Chỉ huy phó'
    reopened = client.get(target).json()['document']
    assert reopened['cong_trinh_kiem_nhiem'] == 'Dự Án Kiêm Nhiệm – Đà Nẵng' and reopened['status'] == 'VERIFIED'
    with system['db'].SessionLocal() as session:
        stored = session.get(system['db'].Document, UUID(doc['id']))
        assert (stored.chuc_vu, stored.chuc_vu_kiem_nhiem, stored.cong_trinh_kiem_nhiem) == ('Chỉ huy trưởng', 'Chỉ huy phó', 'Dự Án Kiêm Nhiệm – Đà Nẵng')
        assert stored.ocr_json['fields']['cong_trinh_kiem_nhiem'] == 'Dự Án Kiêm Nhiệm – Đa Nang'  # OCR evidence kept
    def concurrent_rows():
        book = openpyxl.load_workbook(BytesIO(client.get('/api/export.xlsx').content))
        try:
            assert book.sheetnames == ['Bổ nhiệm', 'Điều chuyển', 'Nhân viên mới', 'Kiêm nhiệm']
            assert [book[n].max_column for n in book.sheetnames] == [8, 9, 11, 9]
            return [row for row in book['Kiêm nhiệm'].iter_rows(min_row=2, values_only=True) if row[1] == name]
        finally:
            book.close()
    assert len(concurrent_rows()) == 1
    row = concurrent_rows()[0]
    assert row[1:] == (name, 'Chỉ huy trưởng', 'Dự Án Hiện Tại – 2025', 'Chỉ huy phó', 'Dự Án Kiêm Nhiệm – Đà Nẵng',
                       datetime(2026, 11, 30), '0905123456', 'test@example.invalid')
    # Revoke removes it from Excel; restore brings it back; audit is recorded.
    assert client.post(target + '/revoke', json={'reason': 'Kiểm thử'}, headers=CONFIRM).status_code == 200
    assert concurrent_rows() == []
    assert client.post(target + '/restore', json={}, headers=CONFIRM).status_code == 200
    assert len(concurrent_rows()) == 1
    assert [event['action'] for event in client.get(target).json()['document']['lifecycle_history']] == ['restore', 'revoke']
    # A second Kiêm nhiệm record can be revoked and permanently deleted.
    other = upload(synthetic_image + b'test-concurrent-delete-' + marker.encode()).json()['document']
    revoked = client.post(f"/api/documents/{other['id']}/revoke", json={'reason': 'Xóa thử'}, headers=CONFIRM).json()['document']
    deleted = client.request('DELETE', f"/api/documents/{other['id']}/permanent", headers=DELETE_CONFIRM,
                             json={'confirmation': 'XÓA VĨNH VIỄN', 'revoked_at': revoked['revoked_at']})
    assert deleted.status_code == 200 and deleted.json()['cleanup_status'] == 'DELETED'
    assert client.get(f"/api/documents/{other['id']}").status_code == 404
    assert client.get(target).status_code == 200


def test_reupload_of_unclassified_original_rereads_only_that_record(system, synthetic_image, monkeypatch):
    """A draft saved as UNKNOWN (e.g. before a type existed) is re-read when its
    exact original is uploaded again; nothing else is touched or created."""
    from app.ocr import OCRResult
    marker = ''.join(chr(ord('a') + int(c, 16)) for c in uuid4().hex[:6])
    name = f'Tái Đọc Thử {marker.capitalize()}'
    unknown_text = 'Tài liệu chưa rõ loại'
    concurrent_text = (f'QUYẾT ĐỊNH\nVề việc kiêm nhiệm công tác đối với ông {name}\nQUYẾT ĐỊNH:\n'
                       f'Điều 1. Ông {name}, sinh ngày 01/02/1990, là Kỹ sư tại công trình Dự Án A, '
                       f'nay kiêm Kỹ sư tại công trình Dự Án B kể từ ngày 01/12/2026.\nSĐT: 0905 111 222\n'
                       f'Email: tai.doc@congty-thu.com.vn\nĐiều 2. Thi hành.')
    calls, current = [], {'text': unknown_text}
    def fake_ocr(_image):
        calls.append(current['text'])
        return OCRResult(current['text'], 90, [], 'vie+eng', 3, .1, 1)
    monkeypatch.setattr(system['main'], 'ocr_image', fake_ocr)
    client = system['client']
    upload = lambda data: client.post('/api/documents', files={'file': ('reupload.png', data, 'image/png')})
    raw = synthetic_image + b'test-reupload-' + marker.encode()
    first = upload(raw).json()['document']
    assert first['document_type'] == 'UNKNOWN' and first['classification_status'] == 'REVIEW'
    # Judged by the current classifier: a retry is a plain duplicate without OCR.
    before_calls = len(calls)
    retry = upload(raw).json()
    assert retry['duplicate'] and 'reclassified' not in retry and len(calls) == before_calls
    # Simulate a record saved before the current classifier version (e.g. v0.5.9).
    with system['db'].SessionLocal() as session:
        legacy = session.get(system['db'].Document, UUID(first['id']))
        legacy.classification_json = {**legacy.classification_json, 'version': 'anchors-v3'}
        session.commit()
    total = client.get('/api/documents?state=all&limit=1').json()['total']
    with system['db'].SessionLocal() as session:
        original = session.get(system['db'].Document, UUID(first['id']))
        stamp, identity = original.updated_at, (original.sha256, original.image_path, original.created_at)
    # Same original, still no evidence: the record is left exactly as it was.
    again = upload(raw).json()
    assert again['duplicate'] and again['reclassified'] is False and again['document']['id'] == first['id']
    with system['db'].SessionLocal() as session:
        assert session.get(system['db'].Document, UUID(first['id'])).updated_at == stamp
    # The current classifier recognises it now: same ID/SHA/image, re-read in place.
    current['text'] = concurrent_text
    reread = upload(raw).json()
    doc = reread['document']
    assert reread['duplicate'] and reread['reclassified'] and doc['id'] == first['id']
    assert (doc['document_type'], doc['classification_status'], doc['status']) == ('CONCURRENT_APPOINTMENT_DECISION', 'CONFIRMED', 'REVIEW')
    assert (doc['ho_ten'], doc['chuc_vu'], doc['chuc_vu_kiem_nhiem'], doc['email']) == (name, 'Kỹ sư', 'Kỹ sư', 'tai.doc@congty-thu.com.vn')
    assert doc['classification']['trigger'] == 'duplicate_upload_reclassification'
    assert client.get('/api/documents?state=all&limit=1').json()['total'] == total
    with system['db'].SessionLocal() as session:
        stored = session.get(system['db'].Document, UUID(first['id']))
        assert (stored.sha256, stored.image_path, stored.created_at) == identity
    # A classified record is never re-read by a duplicate upload.
    before_calls = len(calls)
    plain = upload(raw).json()
    assert plain['duplicate'] and 'reclassified' not in plain and len(calls) == before_calls
    # Revoked or reviewer-saved UNKNOWN drafts are not re-read either.
    current['text'] = unknown_text
    other_raw = synthetic_image + b'test-reupload-revoked-' + marker.encode()
    other = upload(other_raw).json()['document']
    with system['db'].SessionLocal() as session:
        legacy = session.get(system['db'].Document, UUID(other['id']))
        legacy.classification_json = {**legacy.classification_json, 'version': 'anchors-v3'}
        session.commit()
    assert client.post(f"/api/documents/{other['id']}/revoke", json={'reason': 'Thử'}, headers=CONFIRM).status_code == 200
    current['text'] = concurrent_text
    before_calls = len(calls)
    blocked = upload(other_raw).json()
    assert blocked['duplicate'] and 'reclassified' not in blocked and len(calls) == before_calls
    assert blocked['document']['document_type'] == 'UNKNOWN'


def test_export_new_marks_only_new_records_and_keeps_data(system, synthetic_image):
    """"Xuất hồ sơ mới": exportable records not exported before, marked atomically."""
    import openpyxl
    from concurrent.futures import ThreadPoolExecutor
    client = system['client']
    # Mark everything exportable so far, so this test controls what is "new".
    first = client.post('/api/exports', headers=CONFIRM)
    assert first.status_code in (200, 409)
    assert client.post('/api/exports').status_code == 403  # same-origin confirmation required
    assert client.post('/api/exports', headers=CONFIRM).status_code == 409
    marker = 'export-' + uuid4().hex[:8]
    a = make_lifecycle_record(system, synthetic_image, marker + 'A')
    b = make_lifecycle_record(system, synthetic_image, marker + 'B')
    with system['db'].SessionLocal() as session:
        stamps = {d: session.get(system['db'].Document, UUID(d)).updated_at for d in (a['id'], b['id'])}
    summary = client.get('/api/export/summary').json()
    assert summary['new'] == 2 and summary['new_types']['TRANSFER_DECISION'] == 2
    response = client.post('/api/exports', headers=CONFIRM)
    assert response.status_code == 200 and response.headers['X-OCR-Export-Count'] == '2'
    batch_id = response.headers['X-OCR-Export-Batch']
    assert 'OCR_nhan_su_moi_' in response.headers['Content-Disposition']
    book = openpyxl.load_workbook(BytesIO(response.content))
    names = [row[1] for row in book['Điều chuyển'].iter_rows(min_row=2, values_only=True)]
    assert sorted(names) == sorted([a['snapshot']['ho_ten'], b['snapshot']['ho_ten']]) and book['Bổ nhiệm'].max_row == 1
    book.close()
    with system['db'].SessionLocal() as session:
        for doc_id in (a['id'], b['id']):
            row = session.get(system['db'].Document, UUID(doc_id))
            assert row.exported_at is not None and str(row.export_batch_id) == batch_id
            assert row.updated_at == stamps[doc_id]  # the mark is not an edit
    listed = client.get(f"/api/documents?q={marker}").json()['documents']
    assert all(d['exported_at'] and d['export_batch_id'] == batch_id for d in listed)
    assert client.get('/api/export/summary').json()['new'] == 0
    assert client.post('/api/exports', headers=CONFIRM).status_code == 409
    # Only newer records go into the next batch; two clicks never export twice.
    c = make_lifecycle_record(system, synthetic_image, marker + 'C')
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: client.post('/api/exports', headers=CONFIRM), range(2)))
    assert sorted(r.status_code for r in results) == [200, 409]
    second = next(r for r in results if r.status_code == 200)
    assert second.headers['X-OCR-Export-Count'] == '1'
    second_book = openpyxl.load_workbook(BytesIO(second.content))
    assert [row[1] for row in second_book['Điều chuyển'].iter_rows(min_row=2, values_only=True)] == [c['snapshot']['ho_ten']]
    second_book.close()
    history = client.get('/api/exports').json()
    assert history['new'] == 0 and history['batches'][0]['id'] == second.headers['X-OCR-Export-Batch']
    assert history['batches'][1]['id'] == batch_id and history['batches'][1]['document_count'] == 2
    # A past batch can be downloaded again; nothing was deleted or hidden.
    again = client.get(f'/api/exports/{batch_id}.xlsx')
    again_book = openpyxl.load_workbook(BytesIO(again.content))
    assert sorted(row[1] for row in again_book['Điều chuyển'].iter_rows(min_row=2, values_only=True)) == sorted([a['snapshot']['ho_ten'], b['snapshot']['ho_ten']])
    again_book.close()
    assert client.get(f'/api/exports/{uuid4()}.xlsx').status_code == 404
    everything = openpyxl.load_workbook(BytesIO(client.get('/api/export.xlsx').content))
    all_names = [row[1] for row in everything['Điều chuyển'].iter_rows(min_row=2, values_only=True)]
    assert {a['snapshot']['ho_ten'], b['snapshot']['ho_ten'], c['snapshot']['ho_ten']} <= set(all_names)
    everything.close()
    assert client.get(f"/api/documents/{a['id']}").status_code == 200


def test_reread_preview_writes_nothing_and_supplements_respect_review_state(system, synthetic_image, monkeypatch):
    """v0.6.10: preview → selective apply; approved/exported records keep values pending until confirmed."""
    import hashlib
    import openpyxl
    from sqlalchemy import text
    from app.new_employee_extractor import EmployeeOutput
    from app.ocr import OCRResult
    client = system['client']
    assert client.post('/api/exports', headers=CONFIRM).status_code in (200, 409)  # nothing new pending
    name = '__REREAD_' + uuid4().hex[:8] + '__'
    source = f'CHÀO MỪNG NHÂN SỰ MỚI\nANH: {name}\nChức vụ: Chỉ huy trưởng'
    monkeypatch.setattr(system['main'], 'ocr_image', lambda image: OCRResult(source, 95, [], 'vie+eng', 3, .1, 1))
    core = {'ho_ten': name, 'chuc_vu': 'Chỉ huy trưởng', 'ngay_gia_nhap': '2026-12-01'}
    bio = {'ngay_sinh': '1990-01-02', 'chuyen_nganh': 'Kỹ thuật Giả Lập', 'kinh_nghiem': '8 năm 6 tháng',
           'cong_trinh_hien_tai': 'Dự án Giả Lập - 2026', 'ngay_bat_dau_cong_tac': '2026-11-18', 'so_dien_thoai': '0900000000'}
    reading = {'fields': {**core, **dict.fromkeys(bio)}}
    def extract(image, general):
        evidence = {'region': {'bbox': [0, 0, 200, 90], 'is_verified': True}, 'roi_ocr_passes': 2, 'roi_ms': 10,
                    'field_review': {'ho_ten': True, 'kinh_nghiem': True},
                    'profile': {'fields': {'cong_trinh_hien_tai': {'agreed': True, 'method': 'label', 'reads': {'general': bio['cong_trinh_hien_tai']}}}}}
        return EmployeeOutput(dict(reading['fields']), ['Cần đối chiếu họ tên với ảnh gốc.'], 'REVIEW', source), evidence
    monkeypatch.setattr('app.employee_roi_ocr.extract_employee_image', extract)
    upload = lambda tag: client.post('/api/documents', files={'file': (tag + '.png', synthetic_image + tag.encode() + uuid4().hex.encode(), 'image/png')}).json()['document']
    draft = upload('reread-draft')
    endpoint = '/api/documents/' + draft['id']
    assert draft['status'] == 'REVIEW' and not any(draft[k] for k in bio)
    # Later OCR of the same original reads the biography (e.g. a newer extractor).
    reading['fields'] = {**core, 'ho_ten': 'Tên Khác Hẳn', 'chuc_vu': 'Chức Khác', **bio}
    def snapshot(doc_id):
        with system['db'].engine.connect() as conn:
            row = conn.execute(text('SELECT updated_at, ocr_json::text, ho_ten, chuc_vu, cap_bac, ngay_sinh, so_dien_thoai FROM documents WHERE id=:i'), {'i': doc_id}).one()
            events = conn.scalar(text('SELECT count(*) FROM document_field_events WHERE document_id=:i'), {'i': doc_id})
        return tuple(row), events
    before = snapshot(draft['id'])
    assert client.post(endpoint + '/reread-preview').status_code == 403  # same-origin confirmation required
    preview = client.post(endpoint + '/reread-preview', headers=CONFIRM).json()
    assert snapshot(draft['id']) == before  # preview wrote nothing
    proposed = {p['field']: p for p in preview['proposals']}
    assert set(proposed) == set(bio) and preview['mode'] == 'direct'
    assert not {'ho_ten', 'chuc_vu', 'cap_bac'} & set(proposed)
    assert proposed['cong_trinh_hien_tai']['confidence'] == 'HIGH' and proposed['kinh_nghiem']['confidence'] == 'REVIEW'
    stamp = preview['based_on_updated_at']
    # Someone edits the record after the preview: the preview is no longer valid.
    name = name + ' Sửa'  # a real change bumps the record version
    edited = client.patch(endpoint, json={'chuc_vu': 'Chỉ huy trưởng', 'ho_ten': name, 'verify': False}).json()['document']
    assert edited['updated_at'] != stamp
    stale = client.patch(endpoint + '/supplements', headers=CONFIRM, json={'expected_updated_at': stamp, 'apply': {'ngay_sinh': bio['ngay_sinh']}})
    assert stale.status_code == 409 and snapshot(draft['id'])[1] == 0
    assert client.patch(endpoint + '/supplements', headers=CONFIRM, json={'expected_updated_at': edited['updated_at'], 'apply': {'ho_ten': 'X'}}).status_code == 422
    applied = client.patch(endpoint + '/supplements', headers=CONFIRM, json={
        'expected_updated_at': edited['updated_at'], 'apply': {'ngay_sinh': bio['ngay_sinh'], 'kinh_nghiem': bio['kinh_nghiem']},
        'meta': {'kinh_nghiem': {'confidence': 'REVIEW'}}})
    doc = applied.json()['document']
    assert applied.status_code == 200 and applied.json()['mode'] == 'direct'
    assert doc['ngay_sinh'] == bio['ngay_sinh'] and doc['kinh_nghiem'] == bio['kinh_nghiem'] and doc['status'] == 'REVIEW'
    assert doc['cong_trinh_hien_tai'] is None and doc['ho_ten'] == name and doc['chuc_vu'] == 'Chỉ huy trưởng'
    assert set(doc['supplements']['applied']) == {'ngay_sinh', 'kinh_nghiem'}
    assert [(e['action'], e['field']) for e in doc['supplement_history']] and snapshot(draft['id'])[1] == 2
    again = client.patch(endpoint + '/supplements', headers=CONFIRM, json={'expected_updated_at': doc['updated_at'], 'apply': {'ngay_sinh': '1991-01-01'}})
    assert again.status_code == 409  # never overwrites a filled field
    approved = client.patch(endpoint, json={'verify': True, 'expected_updated_at': doc['updated_at'],
                                            'grade': {'cap_bac': '2D', 'confirm': 'manual'}}).json()['document']
    assert approved['status'] == 'VERIFIED' and approved['supplements']['applied'] == {}

    # An approved and exported record: values stay pending, out of Excel and snapshots.
    reading['fields'] = {**core, **dict.fromkeys(bio)}
    accepted = upload('reread-exported')
    accepted_endpoint = '/api/documents/' + accepted['id']
    accepted = client.patch(accepted_endpoint, json={'verify': True, 'grade': {'cap_bac': '2D', 'confirm': 'manual'}}).json()['document']
    exported = client.post('/api/exports', headers=CONFIRM)
    assert exported.status_code == 200
    batch_id, original_file = exported.headers['X-OCR-Export-Batch'], exported.content
    with system['db'].engine.connect() as conn:
        marks = conn.execute(text('SELECT exported_at, export_batch_id, status, cap_bac, grade_status FROM documents WHERE id=:i'), {'i': accepted['id']}).one()
    reading['fields'] = {**core, **bio}
    current_doc = client.get(accepted_endpoint).json()['document']
    preview = client.post(accepted_endpoint + '/reread-preview', headers=CONFIRM).json()
    assert preview['mode'] == 'pending'
    pending = client.patch(accepted_endpoint + '/supplements', headers=CONFIRM, json={
        'expected_updated_at': preview['based_on_updated_at'], 'apply': {'so_dien_thoai': bio['so_dien_thoai'], 'chuyen_nganh': bio['chuyen_nganh']}}).json()
    doc = pending['document']
    assert pending['mode'] == 'pending' and doc['so_dien_thoai'] is None and doc['chuyen_nganh'] is None
    assert set(doc['supplements']['pending']) == {'so_dien_thoai', 'chuyen_nganh'}
    book = openpyxl.load_workbook(BytesIO(client.get('/api/export.xlsx?q=' + name).content))
    rows = [[c.value for c in r] for r in book['Nhân viên mới'].iter_rows(min_row=2)]
    book.close()
    assert [c.value for c in openpyxl.load_workbook(BytesIO(client.get('/api/export.xlsx?q=' + name).content))['Nhân viên mới'][1]][-1] == 'SỐ ĐIỆN THOẠI'
    assert not any(bio['so_dien_thoai'] in str(v or '') or bio['chuyen_nganh'] in str(v or '') for r in rows for v in r)
    assert client.get(f'/api/exports/{batch_id}.xlsx').content == original_file
    assert client.post('/api/exports', headers=CONFIRM).status_code == 409  # not "new" again
    reviewed = client.patch(accepted_endpoint + '/supplements/review', headers=CONFIRM, json={
        'expected_updated_at': doc['updated_at'], 'confirm': ['so_dien_thoai'], 'discard': ['chuyen_nganh']}).json()['document']
    assert reviewed['so_dien_thoai'] == bio['so_dien_thoai'] and reviewed['chuyen_nganh'] is None
    assert reviewed['status'] == 'VERIFIED' and reviewed['supplements']['pending'] == {}
    with system['db'].engine.connect() as conn:
        assert conn.execute(text('SELECT exported_at, export_batch_id, status, cap_bac, grade_status FROM documents WHERE id=:i'), {'i': accepted['id']}).one() == marks
        actions = [r[0] for r in conn.execute(text('SELECT action FROM document_field_events WHERE document_id=:i ORDER BY created_at, action'), {'i': accepted['id']})]
    assert sorted(actions) == ['supplement_confirmed', 'supplement_discarded', 'supplement_pending', 'supplement_pending']
    assert client.get(f'/api/exports/{batch_id}.xlsx').content == original_file
    assert client.patch(accepted_endpoint + '/supplements/review', headers=CONFIRM, json={
        'expected_updated_at': current_doc['updated_at'], 'confirm': ['so_dien_thoai']}).status_code == 409
    # Permanent deletion still works with audit rows present (cascade).
    revoked = revoke(system, accepted).json()['document']
    assert permanent_request(system, accepted['id'], revoked['revoked_at']).status_code == 200
    with system['db'].engine.connect() as conn:
        assert conn.scalar(text('SELECT count(*) FROM document_field_events WHERE document_id=:i'), {'i': accepted['id']}) == 0


def test_export_snapshot_is_the_exact_file_and_legacy_batches_are_labelled_reconstructions(system, synthetic_image):
    """v0.6.7: re-download returns the stored original; older batches only a labelled reconstruction."""
    import hashlib
    import openpyxl
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    client = system['client']
    assert client.post('/api/exports', headers=CONFIRM).status_code in (200, 409)  # start from nothing new
    marker = 'snap-' + uuid4().hex[:8]
    a = make_lifecycle_record(system, synthetic_image, marker + 'A')
    b = make_lifecycle_record(system, synthetic_image, marker + 'B')
    exported = client.post('/api/exports', headers=CONFIRM)
    assert exported.status_code == 200
    batch_id, original = exported.headers['X-OCR-Export-Batch'], exported.content
    with system['db'].engine.connect() as conn:
        stored = conn.execute(text('SELECT workbook, workbook_sha256, workbook_format FROM document_export_batches WHERE id=:id'),
                              {'id': batch_id}).one()
    assert bytes(stored[0]) == original and stored[1] == hashlib.sha256(original).hexdigest()
    assert stored[2] == 'workspace-xlsx-8-9-11-9'
    # Editing a record after the export does not change the re-downloaded file.
    patched = client.patch(f"/api/documents/{a['id']}", json={'ho_ten': 'Đã Sửa Sau Khi Xuất'})
    assert patched.status_code == 200
    again = client.get(f'/api/exports/{batch_id}.xlsx')
    assert again.status_code == 200 and again.content == original
    assert again.headers['X-OCR-Export-Snapshot'] == 'ORIGINAL' and 'TAI_TAO' not in again.headers['Content-Disposition']
    listed = {x['id']: x for x in client.get('/api/exports').json()['batches']}
    assert listed[batch_id]['snapshot'] == 'ORIGINAL' and listed[batch_id]['records_edited_since'] == 1
    # The database refuses to replace a stored snapshot.
    with system['db'].engine.begin() as conn:
        with pytest.raises(DBAPIError, match='immutable'):
            with conn.begin_nested():
                conn.execute(text("UPDATE document_export_batches SET workbook='\\x00'::bytea WHERE id=:id"), {'id': batch_id})
    # A batch exported before snapshots existed: no original, labelled reconstruction only.
    c = make_lifecycle_record(system, synthetic_image, marker + 'C')
    legacy_id = str(uuid4())
    with system['db'].engine.begin() as conn:
        conn.execute(text("INSERT INTO document_export_batches (id, document_count, counts) VALUES (:id, 1, '{}'::jsonb)"), {'id': legacy_id})
        conn.execute(text('UPDATE documents SET exported_at=now(), export_batch_id=:b, updated_at=updated_at WHERE id=:d'),
                     {'b': legacy_id, 'd': c['id']})
    with system['db'].engine.begin() as conn:
        with pytest.raises(DBAPIError, match='only be stored when the export is created'):
            with conn.begin_nested():
                conn.execute(text("UPDATE document_export_batches SET workbook='\\x00'::bytea WHERE id=:id"), {'id': legacy_id})
    rebuilt = client.get(f'/api/exports/{legacy_id}.xlsx')
    assert rebuilt.status_code == 200 and rebuilt.headers['X-OCR-Export-Snapshot'] == 'RECONSTRUCTED_NOT_STORED'
    assert 'TAI_TAO_du_lieu_hien_tai' in rebuilt.headers['Content-Disposition']
    book = openpyxl.load_workbook(BytesIO(rebuilt.content))
    assert [book[n].max_column for n in book.sheetnames] == [8, 9, 11, 9]
    book.close()
    assert {x['id']: x for x in client.get('/api/exports').json()['batches']}[legacy_id]['snapshot'] == 'NOT_STORED'
    # Permanently deleting a record removes the snapshot that contains it (never edits it).
    doc = revoke(system, b).json()['document']
    assert permanent_request(system, b['id'], doc['revoked_at']).status_code == 200
    with system['db'].engine.connect() as conn:
        purged = conn.execute(text('SELECT workbook IS NULL, workbook_purged_at IS NOT NULL, workbook_purge_reason, document_count '
                                   'FROM document_export_batches WHERE id=:id'), {'id': batch_id}).one()
    assert purged == (True, True, 'PERMANENT_DELETE', 2)
    after = client.get(f'/api/exports/{batch_id}.xlsx')
    assert after.headers['X-OCR-Export-Snapshot'] == 'RECONSTRUCTED_PURGED' and after.content != original
    entry = {x['id']: x for x in client.get('/api/exports').json()['batches']}[batch_id]
    assert entry['snapshot'] == 'PURGED' and entry['records_missing'] == 1


def test_ocr_results_are_saved_automatically_and_edits_are_separate_from_approval(system, synthetic_image, monkeypatch):
    """Upload = saved (REVIEW/UNKNOWN too); Save edits != approve; no silent overwrite."""
    from app.ocr import OCRResult
    marker = ''.join(chr(ord('a') + int(c, 16)) for c in uuid4().hex[:6])
    transfer = (f'QUYẾT ĐỊNH\nVề việc điều chuyển công tác\nĐiều 1. Điều chuyển công tác đối với ông Tự Lưu {marker.capitalize()}, '
                'là Kỹ sư tại công trình Dự Án A, nay đến làm Chỉ huy phó tại công trình kể từ ngày 23/11/2026.\nĐiều 2. Thi hành.')
    texts = iter([transfer, 'Tài liệu chưa rõ loại ' + marker])
    monkeypatch.setattr(system['main'], 'ocr_image', lambda _: OCRResult(next(texts), 90, [], 'vie+eng', 3, .1, 1))
    client = system['client']
    upload = lambda data: client.post('/api/documents', files={'file': ('auto.png', data, 'image/png')})
    raw = synthetic_image + b'test-autosave-' + marker.encode()
    first = upload(raw).json()['document']
    unknown = upload(synthetic_image + b'test-autosave-unknown-' + marker.encode()).json()['document']
    # Both are stored right after OCR, without any save action, in their own state.
    with system['db'].SessionLocal() as session:
        for doc in (first, unknown):
            row = session.get(system['db'].Document, UUID(doc['id']))
            assert row is not None and row.status != 'VERIFIED' and row.exported_at is None and row.ocr_json
        # Classified records keep the raw OCR; UNKNOWN keeps only the original image by design.
        assert session.get(system['db'].Document, UUID(first['id'])).raw_text
        assert session.get(system['db'].Document, UUID(unknown['id'])).raw_text == ''
    assert first['status'] in ('SUCCESS', 'REVIEW') and first['ho_ten']
    assert unknown['document_type'] == 'UNKNOWN' and unknown['status'] == 'REVIEW'
    target = f"/api/documents/{first['id']}"
    stamp = first['updated_at']
    # "Save changes" stores the edit and never approves.
    saved = client.patch(target, json={'cong_trinh_dieu_chuyen': 'Dự Án B', 'verify': False, 'expected_updated_at': stamp})
    assert saved.status_code == 200
    doc = saved.json()['document']
    assert doc['cong_trinh_dieu_chuyen'] == 'Dự Án B' and doc['status'] == first['status'] != 'VERIFIED' and doc['updated_at'] != stamp
    # A second editor still holding the old version cannot overwrite silently.
    stale = client.patch(target, json={'ho_ten': 'Người Khác', 'verify': False, 'expected_updated_at': stamp})
    assert stale.status_code == 409
    assert client.get(target).json()['document']['ho_ten'] == first['ho_ten']
    # Approving is its own explicit action.
    approved = client.patch(target, json={'verify': True, 'expected_updated_at': doc['updated_at']}).json()['document']
    assert approved['status'] == 'VERIFIED' and approved['exported_at'] is None
    # "Save changes" on a verified record keeps it verified while complete.
    edited = client.patch(target, json={'chuc_vu': 'Chỉ huy trưởng', 'verify': False}).json()['document']
    assert edited['status'] == 'VERIFIED' and edited['chuc_vu'] == 'Chỉ huy trưởng'
    # Uploading the same original again never re-runs OCR over the reviewed record.
    again = upload(raw).json()
    assert again['duplicate'] and 'reclassified' not in again and again['document']['chuc_vu'] == 'Chỉ huy trưởng'
    assert again['document']['id'] == first['id']


def test_ocr_engine_failure_keeps_the_original_and_can_be_retried_in_place(system, synthetic_image, monkeypatch):
    from app.ocr import OCRResult
    marker = ''.join(chr(ord('a') + int(c, 16)) for c in uuid4().hex[:6])
    state = {'fail': True}
    def engine(_image):
        if state['fail']:
            raise RuntimeError('tesseract crashed')
        return OCRResult(f'QUYẾT ĐỊNH\nVề việc điều chuyển công tác\nĐiều 1. Điều chuyển công tác đối với ông Thử Lại {marker.capitalize()}, '
                         'là Kỹ sư tại công trình A, nay đến làm Kỹ sư tại công trình B kể từ ngày 23/11/2026.\nĐiều 2. Thi hành.',
                         90, [], 'vie+eng', 3, .1, 1)
    monkeypatch.setattr(system['main'], 'ocr_image', engine)
    client = system['client']
    raw = synthetic_image + b'test-engine-failure-' + marker.encode()
    upload = lambda: client.post('/api/documents', files={'file': ('fail.png', raw, 'image/png')})
    failed = upload()
    assert failed.status_code == 201
    doc = failed.json()['document']
    assert doc['ocr_failed'] and doc['status'] == 'REVIEW' and doc['document_type'] == 'UNKNOWN'
    assert any('Nhận diện thất bại' in w for w in doc['warnings'])
    assert client.get(f"/api/documents/{doc['id']}/image").content == raw
    # Still failing: the record is left as it was.
    still = upload().json()
    assert still['duplicate'] and still['reclassified'] is False and still['document']['ocr_failed']
    state['fail'] = False
    retried = upload().json()
    assert retried['duplicate'] and retried['reclassified'] and retried['document']['id'] == doc['id']
    assert retried['document']['ocr_failed'] is False and retried['document']['document_type'] == 'TRANSFER_DECISION'
    assert retried['document']['classification']['trigger'] == 'ocr_retry_after_failure'
