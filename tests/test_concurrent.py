"""Kiêm nhiệm: classification, Article-1 extraction, export. Synthetic text only."""
from datetime import datetime
from io import BytesIO
from types import SimpleNamespace

import pytest
from openpyxl import load_workbook

from app.concurrent_extractor import REVIEW_WARNING, TITLE_WITHOUT_CLAUSE, extract_concurrent
from app.document_classifier import APPOINTMENT, CONCURRENT, TRANSFER, UNKNOWN, classify_document
from app.document_processing import process_ocr_result
from app.excel import (APPOINTMENT_HEADERS, CONCURRENT_HEADERS, EMPLOYEE_HEADERS, TRANSFER_HEADERS as HEADERS, WORKSPACE_SHEETS,
                       build_workspace_xlsx, export_exclusion, export_summary)

HEADER = ('Số: 1800 /QĐ-TST Đà Nẵng, ngày 30 tháng 11 năm 2026\nQUYẾT ĐỊNH\n'
          'Về việc kiêm nhiệm công tác đối với ông Nhân Sự Thử\nCăn cứ Điều lệ công ty;\nQUYẾT ĐỊNH:\n')
ARTICLE = ('Điều 1. Ông Nhân Sự Thử, sinh ngày 01/02/1990, là Chỉ huy trưởng tại\n'
           'công trình Dự Án Hiện Tại – 2025, Dự Án Phụ (12 căn) – 2024 và Nhà Kho Thử, nay kiêm Chỉ huy phó tại công\n'
           'trình Dự Án Kiêm Nhiệm – Đà Nẵng kể từ ngày 30/1 1/2026.\nSĐT: 0905 123 456\nEmail: thu.nst@congty-thu.com.vn\n')
FOOTER = ('Điều 2. Ông Nhân Sự Thử nhận nhiệm vụ từ Giám đốc Dự án công trình Dự Án Kiêm Nhiệm – Đà Nẵng;\n'
          'Ông Nhân Sự Thử được nhận nguyên lương. SĐT: 0911 111 111\n'
          'Điều 3. Giám đốc Dự án và ông Nhân Sự Thử chịu trách nhiệm thi hành Quyết định này.')
TEXT = HEADER + ARTICLE + FOOTER
EXPECTED = {'ho_ten': 'Nhân Sự Thử', 'chuc_vu': 'Chỉ huy trưởng',
            'cong_trinh_hien_tai': 'Dự Án Hiện Tại – 2025, Dự Án Phụ (12 căn) – 2024 và Nhà Kho Thử',
            'chuc_vu_kiem_nhiem': 'Chỉ huy phó', 'cong_trinh_kiem_nhiem': 'Dự Án Kiêm Nhiệm – Đà Nẵng',
            'ngay_hieu_luc': '2026-11-30', 'so_dien_thoai': '0905123456', 'email': 'thu.nst@congty-thu.com.vn'}


def test_title_is_primary_evidence_and_article_clause_corroborates():
    full = classify_document(TEXT)
    assert (full.document_type, full.evidence) == (CONCURRENT, ['concurrent_title', 'article_1_nay_kiem'])
    title_only = classify_document(TEXT.replace('nay kiêm', 'nay giữ'))
    assert (title_only.document_type, title_only.classification_status, title_only.evidence) == \
           (CONCURRENT, 'CONFIRMED', ['concurrent_title', 'article_1_nay_kiem_missing'])
    clause_only = classify_document(TEXT.replace('Về việc kiêm nhiệm công tác', 'Về việc công tác'))
    assert (clause_only.document_type, clause_only.evidence) == (UNKNOWN, ['concurrent_clause_without_title'])


@pytest.mark.parametrize('title', ['Về việc kiêm\nnhiệm công tác', 'Ve viec kiem nhiem cong tac',
                                   'Về việc kiêmnhiệm công tác', 'Về việc kiêm - nhiệm, công tác',
                                   'Vé viêc kiêm nhiêm công tác'])
def test_title_survives_ocr_line_breaks_missing_marks_and_punctuation(title):
    assert classify_document(TEXT.replace('Về việc kiêm nhiệm công tác', title)).document_type == CONCURRENT


def test_kiem_tra_is_not_kiem_nhiem_and_other_types_are_unchanged():
    inspection = TEXT.replace('Về việc kiêm nhiệm công tác', 'Về việc kiểm tra công tác').replace('nay kiêm', 'nay kiểm tra')
    assert classify_document(inspection).document_type == UNKNOWN
    assert classify_document(inspection).evidence == ['insufficient_document_evidence']
    appointment = ('QUYẾT ĐỊNH\nVề việc bổ nhiệm\nĐiều 1. Bổ nhiệm ông A, là Kỹ sư, nay giữ chức vụ Trưởng nhóm '
                   'kể từ ngày 02/11/2026.\nCấp bậc: 3B\nĐiều 2. Thi hành.')
    transfer = 'QUYẾT ĐỊNH\nVề việc điều chuyển công tác\nĐiều 1. Điều chuyển ông A.\nĐiều 2. Thi hành.'
    assert classify_document(appointment).document_type == APPOINTMENT
    assert classify_document(transfer).document_type == TRANSFER
    both = appointment.replace('Về việc bổ nhiệm', 'Về việc bổ nhiệm và kiêm nhiệm công tác')
    assert classify_document(both).evidence == ['conflicting_document_anchors']


def test_extracts_all_eight_fields_from_article_1_only():
    parsed = extract_concurrent(TEXT)
    assert parsed.fields == EXPECTED
    assert parsed.status == 'REVIEW' and parsed.warnings == [REVIEW_WARNING]
    assert '0911' not in parsed.article1_text and '@' not in parsed.article1_text


def test_identical_roles_are_kept_as_two_fields_with_two_projects():
    parsed = extract_concurrent(TEXT.replace('nay kiêm Chỉ huy phó', 'nay kiêm Chỉ huy trưởng'))
    assert parsed.fields['chuc_vu'] == parsed.fields['chuc_vu_kiem_nhiem'] == 'Chỉ huy trưởng'
    assert parsed.fields['cong_trinh_hien_tai'] != parsed.fields['cong_trinh_kiem_nhiem']


def test_email_is_optional_and_never_rewritten():
    assert extract_concurrent(TEXT.replace('Email: thu.nst@congty-thu.com.vn\n', '')).fields['email'] is None
    assert extract_concurrent(TEXT.replace('Email: thu.nst@congty-thu.com.vn\n', '')).warnings == [REVIEW_WARNING]
    broken = extract_concurrent(TEXT.replace('thu.nst@congty-thu.com.vn', 'thu.nst@congty-thu'))
    assert broken.fields['email'] is None and any(w.startswith('Email') for w in broken.warnings)
    # The Article-2 area is never read for an email.
    later = extract_concurrent(TEXT.replace('Email: thu.nst@congty-thu.com.vn\n', '') + '\nEmail: other@x.vn')
    assert later.fields['email'] is None


def test_project_written_differently_later_is_reported_not_copied():
    text = TEXT.replace('trình Dự Án Kiêm Nhiệm – Đà Nẵng kể', 'trình Dự An Kiem Nhiem – Da Nang kể')
    parsed = extract_concurrent(text)
    assert parsed.fields['cong_trinh_kiem_nhiem'] == 'Dự An Kiem Nhiem – Da Nang'
    assert any('Dự Án Kiêm Nhiệm – Đà Nẵng' in w and w.startswith('Công trình kiêm nhiệm') for w in parsed.warnings)
    # Dash typography alone is not reported.
    same = extract_concurrent(TEXT.replace('Dự Án Kiêm Nhiệm – Đà Nẵng kể', 'Dự Án Kiêm Nhiệm - Đà Nẵng kể'))
    assert not any(w.startswith('Công trình kiêm nhiệm') for w in same.warnings)


def test_unreadable_values_stay_empty_and_are_flagged():
    garbled = TEXT.replace('SĐT: 0905 123 456', 'SĐT: 0905 123 §56').replace('30/1 1/2026', '31/11/2026')
    parsed = extract_concurrent(garbled)
    assert parsed.fields['so_dien_thoai'] is None and parsed.fields['ngay_hieu_luc'] is None
    assert any('SĐT' in w for w in parsed.warnings) and any('ngày hiệu lực' in w for w in parsed.warnings)
    broken = extract_concurrent(TEXT.replace(', nay kiêm', ', nay sẽ'))
    assert all(broken.fields[k] is None for k in ('ho_ten', 'chuc_vu', 'chuc_vu_kiem_nhiem', 'ngay_hieu_luc'))
    assert broken.status == 'REVIEW'


def test_missing_article_1_extracts_nothing():
    parsed = extract_concurrent(HEADER)
    assert all(v is None for v in parsed.fields.values()) and parsed.status == 'REVIEW'


def test_pipeline_dispatches_reports_field_review_and_never_succeeds_automatically():
    result = process_ocr_result(SimpleNamespace(text=TEXT, confidence=95, words=[]))
    assert result.classification.document_type == CONCURRENT and result.status == 'REVIEW'
    assert result.fields == EXPECTED and result.ocr_json['extractor_version'] == 'concurrent-article1-v2'
    assert result.ocr_json['field_review'] == {'ho_ten': False, 'chuc_vu': False, 'chuc_vu_kiem_nhiem': False,
        'ngay_hieu_luc': False, 'cong_trinh_hien_tai': True, 'cong_trinh_kiem_nhiem': True,
        'so_dien_thoai': False, 'email': False}
    title_only = process_ocr_result(SimpleNamespace(text=TEXT.replace('nay kiêm', 'nay giữ'), confidence=95, words=[]))
    assert title_only.classification.document_type == CONCURRENT and TITLE_WITHOUT_CLAUSE in title_only.warnings


def record(**changes):
    base = dict(document_type=CONCURRENT, classification_status='CONFIRMED', status='VERIFIED', ho_ten='Nhân Sự Thử',
                chuc_vu='Chỉ huy trưởng', cong_trinh_hien_tai='Dự Án A', chuc_vu_kiem_nhiem='Chỉ huy trưởng',
                cong_trinh_kiem_nhiem='Dự Án B', ngay_hieu_luc='2026-11-30', so_dien_thoai='0905123456',
                email='thu.nst@congty-thu.com.vn')
    return {**base, **changes}


def test_export_rules_and_nine_column_sheet_with_unchanged_existing_sheets():
    assert export_exclusion(record()) is None
    assert export_exclusion(record(status='REVIEW')) == 'OCR_REVIEW'
    assert export_exclusion(record(chuc_vu_kiem_nhiem='')) == 'MISSING_FIELDS'
    assert export_exclusion(record(so_dien_thoai='', email='', cong_trinh_hien_tai='')) is None  # optional fields
    summary = export_summary([record(), record(status='REVIEW')])
    assert summary[CONCURRENT] == {'exported': 1, 'excluded': 1, 'reasons': {'OCR_REVIEW': 1}}
    book = load_workbook(BytesIO(build_workspace_xlsx([record(), record(ho_ten='Người Khác', so_dien_thoai='', email='')])))
    assert book.sheetnames == list(WORKSPACE_SHEETS) == ['Bổ nhiệm', 'Điều chuyển', 'Nhân viên mới', 'Kiêm nhiệm']
    assert [book[n].max_column for n in WORKSPACE_SHEETS[:3]] == [8, 9, 11]
    assert [c.value for c in book['Bổ nhiệm'][1]] == APPOINTMENT_HEADERS
    assert [c.value for c in book['Điều chuyển'][1]] == HEADERS
    assert [c.value for c in book['Nhân viên mới'][1]] == EMPLOYEE_HEADERS
    sheet = book['Kiêm nhiệm']
    assert [c.value for c in sheet[1]] == CONCURRENT_HEADERS and sheet.max_column == 9 and sheet.max_row == 3
    assert CONCURRENT_HEADERS[-1] == 'EMAIL'
    assert [c.value for c in sheet[2]] == [1, 'Nhân Sự Thử', 'Chỉ huy trưởng', 'Dự Án A', 'Chỉ huy trưởng', 'Dự Án B',
                                           datetime(2026, 11, 30), '0905123456', 'thu.nst@congty-thu.com.vn']
    assert sheet['G2'].number_format == 'dd/mm/yyyy' and sheet['H2'].data_type == 's' and sheet['I2'].data_type == 's'
    assert sheet['H3'].value in (None, '') and sheet['I3'].value in (None, '')
    assert book.active.title == 'Kiêm nhiệm' and sheet.freeze_panes == 'A2'
    book.close()


@pytest.mark.parametrize('payload', ['=HYPERLINK("x")', '+SUM(1)'])
def test_ocr_text_is_never_a_formula(payload):
    book = load_workbook(BytesIO(build_workspace_xlsx([record(cong_trinh_kiem_nhiem=payload)])))
    cell = book['Kiêm nhiệm']['F2']
    assert cell.value == payload and cell.data_type == 's'
    book.close()
