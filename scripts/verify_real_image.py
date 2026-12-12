"""Opt-in verification of a supplied real image, only inside the private test cluster.

Detailed OCR and field values go exclusively to a Git-ignored .cache directory.
Ground truth must be a separately reviewed six-field JSON, never inferred here.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import date
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import argparse
import json
import os
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True, type=Path)
    parser.add_argument('--ground-truth', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    from sqlalchemy import create_engine, select, text
    from sqlalchemy.engine import make_url
    from openpyxl import load_workbook

    marker = os.environ.get('OCR_TEST_RUN_ID', '')
    url = make_url(os.environ.get('OCR_TEST_DATABASE_URL', 'postgresql+psycopg://invalid'))
    run_root = ROOT / '.cache' / ('system-verification-' + marker)
    if (not marker.isalnum() or url.host != '127.0.0.1' or not url.port or url.port in (5432, 5433)
            or url.database != 'ocr_test_' + marker
            or args.output.resolve() != (run_root / 'real-image').resolve()
            or Path(os.environ.get('STORAGE_DIR', '')).resolve() != (run_root / 'images').resolve()):
        raise RuntimeError('Refusing real-image test outside the isolated verification run')
    engine = create_engine(url, connect_args={'connect_timeout': 3})
    try:
        with engine.connect() as connection:
            actual_db, actual_port, actual_directory = connection.execute(text(
                "SELECT current_database(), inet_server_port(), current_setting('data_directory')"
            )).one()
            if (actual_db != url.database or actual_port != url.port
                    or Path(actual_directory).resolve() != (run_root / 'pgdata').resolve()):
                raise RuntimeError('Unexpected database/cluster; no image will be uploaded')
    finally:
        engine.dispose()
    os.environ['DATABASE_URL'] = os.environ['OCR_TEST_DATABASE_URL']

    from app.ocr import ocr_image_details
    from app.parser import FIELDS, extract_article_1
    from app.storage import validate_image
    raw = args.image.read_bytes()
    original_hash = sha256(raw).hexdigest()
    expected = json.loads(args.ground_truth.read_text(encoding='utf-8-sig'))
    if set(expected) != set(FIELDS):
        raise ValueError('Ground truth must contain exactly the six business fields')
    image, mime, _ = validate_image(raw)
    ocr = ocr_image_details(image)
    extracted = extract_article_1(ocr.text, ocr_words=ocr.words)
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    (output / 'raw-ocr.txt').write_text(ocr.text, encoding='utf-8')
    (output / 'article1.txt').write_text(extracted.article1_text, encoding='utf-8')
    verdicts = {}
    for key in FIELDS:
        actual = extracted.fields[key]
        verdicts[key] = ('MISSING' if actual is None and expected[key] is not None
                         else 'INCORRECT' if actual != expected[key]
                         else 'REVIEW' if extracted.status == 'REVIEW' else 'CORRECT')
    report = {'image_sha256': original_hash, 'image_dimensions': image.size,
              'ocr_seconds': round(ocr.seconds, 3), 'language': ocr.language, 'psm': ocr.psm,
              'confidence': ocr.confidence, **asdict(extracted), 'field_verdicts': verdicts}
    try:
        from fastapi.testclient import TestClient
        from app.main import app
        from app.db import Document, SessionLocal, engine as app_engine
        from app.excel import HEADERS
        from uuid import UUID
        with TestClient(app) as client:
            started = time.perf_counter()
            uploaded = client.post('/api/documents', files={'file': (args.image.name, raw, mime)})
            assert uploaded.status_code == 201
            document = uploaded.json()['document']
            assert {key: document[key] for key in FIELDS} == extracted.fields
            assert document['status'] == extracted.status
            assert 'email' not in document
            assert '@' not in document['raw_text'] and '@' not in document['article1_text']
            original = client.get(f"/api/documents/{document['id']}/image")
            assert original.status_code == 200 and original.content == raw
            duplicate = client.post('/api/documents', files={'file': (args.image.name, raw, mime)})
            assert duplicate.json()['duplicate'] is True
            assert duplicate.json()['document']['id'] == document['id']
            with SessionLocal() as session:
                record = session.scalar(select(Document).where(Document.id == UUID(document['id'])))
                assert record.sha256 == original_hash and record.size_bytes == len(raw)
                assert isinstance(record.ngay_dieu_chuyen, date)
                assert record.so_dien_thoai == (extracted.fields['so_dien_thoai'] or '')
                assert set(record.ocr_json['fields']) == set(FIELDS)
                assert '@' not in record.raw_text and '@' not in record.article1_text
                path = (run_root / 'images' / record.image_path).resolve()
                assert path.is_relative_to((run_root / 'images').resolve()) and path.read_bytes() == raw
            report['database'] = {'status': 'PASS', 'original_bytes': 'PASS', 'duplicate': 'PASS', 'date_type': 'DATE'}
            exported = client.get('/api/export.xlsx', params={'q': document['ho_ten'] or ''})
            assert exported.status_code == 200
            (output / 'result.xlsx').write_bytes(exported.content)
            book = load_workbook(BytesIO(exported.content))
            try:
                sheet = book.active
                assert sheet.max_column == 7 and list(next(sheet.values)) == HEADERS
                matching = [row for row in sheet.iter_rows(min_row=2) if row[1].value == document['ho_ten']]
                assert len(matching) == 1
                row = matching[0]
                assert row[3].value == document['so_dien_thoai'] and row[3].data_type == 's'
                assert row[6].value == date.fromisoformat(document['ngay_dieu_chuyen']).strftime('%d/%m/%Y')
                assert '@' not in repr(list(sheet.values))
                report['excel'] = {'status': 'PASS', 'columns': sheet.max_column, 'headers': HEADERS,
                                   'phone_cell_type': row[3].data_type, 'phone_value': row[3].value,
                                   'date_value': row[6].value}
            finally:
                book.close()
            report['api_seconds'] = round(time.perf_counter() - started, 3)
        app_engine.dispose()
        assert sha256(args.image.read_bytes()).hexdigest() == original_hash
        report['source_image_unchanged'] = True
        report['passed'] = all(value == 'CORRECT' for value in verdicts.values())
    except Exception as error:
        report['passed'] = False
        report['error_type'] = type(error).__name__
    (output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    # Do not print personnel data into a general runtime log.
    print(json.dumps({'real_image_passed': report['passed'], 'field_verdicts': verdicts,
                      'ocr_seconds': report['ocr_seconds'], 'artifacts': str(output.relative_to(ROOT))}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
