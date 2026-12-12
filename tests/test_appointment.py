from types import SimpleNamespace

import pytest
from PIL import Image

from app.appointment_extractor import extract_appointment
from app.document_classifier import APPOINTMENT, TRANSFER, UNKNOWN, classify_document
from app.document_processing import process_ocr_result


HEADER = 'Số: 008 /QĐ-TST\nĐà Nẵng, ngày 12 tháng 02 năm 2026\nQUYẾT ĐỊNH\nVề việc bổ nhiệm'
ARTICLE = ('Điều 1. Bổ nhiệm bà Nhân Sự Thử, sinh ngày 05/09/1990, là Kỹ sư\n'
           'Phòng Thiết kế, nay giữ chức vụ Trưởng bộ phận - Thiết kế có hiệu lực kể từ ngày 19/02/2026.\n'
           'Cấp bậc: 3A\nSĐT: 0901 234 567\nEmail: malformed(@example.invalid')
FOOTER = '\nĐiều 2. Cấp bậc: 2D. Ngày 12/09/2000.\nSố điện thoại: 0960 888 999\nĐiều 3. Thi hành.'
TEXT = f'{HEADER}\n{ARTICLE}{FOOTER}'


def test_dispatch_extracts_all_fields_with_distinct_header_and_article_sources():
    result = process_ocr_result(SimpleNamespace(text=TEXT, confidence=95, words=[]))
    assert result.classification.document_type == APPOINTMENT
    assert result.fields == {'ho_ten': 'Nhân Sự Thử',
        'chuc_vu_cu': 'Kỹ sư Phòng Thiết kế', 'chuc_vu_moi': 'Trưởng bộ phận - Thiết kế',
        'cap_bac': '3A', 'ngay_ky': '2026-02-12', 'ngay_hieu_luc': '2026-02-19', 'so_dien_thoai': '0901234567'}
    assert result.status == 'SUCCESS'
    assert 'Điều 2' not in result.article1_text
    assert 'Ngày ký' not in result.article1_text and 'Số:' not in result.article1_text
    assert 'Email' not in result.article1_text and '@' not in result.raw_text


@pytest.mark.parametrize('text,kind', [
    ('QUYẾT ĐỊNH\nĐiều 1. Bổ nhiệm bà A giữ chức vụ B.\nĐiều 2. Thi hành.', APPOINTMENT),
    ('Về việc bổ nhiệm\nĐiều 1. Bổ nhiệm ông A, giữ chức vụ B.', APPOINTMENT),
    ('QUYẾT ĐỊNH\nVề việc điều chuyển công tác\nĐiều 1. Điều chuyển.\nĐiều 2. Bổ nhiệm.', TRANSFER),
    ('QUYẾT ĐỊNH\nVề việc bổ nhiệm\nVề việc điều chuyển công tác\nĐiều 1. Bổ nhiệm bà A.', UNKNOWN),
])
def test_type_uses_title_and_first_article(text, kind):
    assert classify_document(text).document_type == kind


def test_missing_grade_and_signing_date_are_not_inferred():
    article = ARTICLE.replace('Cấp bậc: 3A\n', '')
    result = extract_appointment('QUYẾT ĐỊNH\nCăn cứ Luật, ngày 10 tháng 01 năm 2024\n' + article + FOOTER)
    assert result.status == 'REVIEW'
    assert result.fields['cap_bac'] is None and result.fields['ngay_ky'] is None
    assert result.fields['ngay_hieu_luc'] == '2026-02-19'


def test_uncertain_handwritten_signing_date_stays_empty_but_is_optional():
    with Image.new('RGB', (80, 40), 'white') as image:
        from PIL import ImageDraw
        ImageDraw.Draw(image).rectangle((12, 10, 23, 19), fill='blue')
        start = TEXT.index('12 tháng')
        words = [dict(left=10, top=9, width=17, height=12, start=start, end=start + 2)]
        result = extract_appointment(TEXT, words=words, image=image)
    # Blue-ink digits are never guessed; since v0.5.8 a missing signing date
    # no longer blocks the record (the workbook uses the effective date).
    assert result.fields['ngay_ky'] is None and result.status == 'SUCCESS'
    assert not any('ngày ký' in warning for warning in result.warnings)
    assert result.fields['ngay_hieu_luc'] == '2026-02-19'


def test_appointment_without_decision_number_has_no_warning():
    result = extract_appointment(TEXT.split('\n', 1)[1])
    assert result.status == 'SUCCESS' and result.warnings == []
    assert 'so_quyet_dinh' not in result.fields


def test_missing_article_and_multiple_appointments_never_mix_employees():
    assert not any(extract_appointment(HEADER + FOOTER).fields.values())
    multiple = extract_appointment(HEADER + '\n' + ARTICLE + '\nBổ nhiệm ông Kiểm Thử Hai, giữ chức vụ mới.' + FOOTER)
    assert multiple.status == 'REVIEW' and multiple.fields['ho_ten'] is None
    assert multiple.fields['chuc_vu_moi'] is None


def test_optional_previous_role_and_missing_article_two():
    text = HEADER + '\nĐiều 1. Bổ nhiệm bà Nhân Sự Thử giữ chức vụ Chuyên viên từ ngày 19/02/2026.\nCấp bậc: 4A\nĐiều 3. Thi hành.'
    result = extract_appointment(text)
    assert result.fields['ho_ten'] == 'Nhân Sự Thử'
    assert result.fields['chuc_vu_cu'] is None and result.fields['chuc_vu_moi'] == 'Chuyên viên'
    assert result.status == 'REVIEW' and 'Điều 3' not in result.article1_text
