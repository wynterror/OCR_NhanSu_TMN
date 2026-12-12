"""Signing-date line locator: a review aid that never reads or fills values."""
from types import SimpleNamespace

import pytest
from PIL import Image

from app.appointment_extractor import extract_appointment, signing_region
from app.document_processing import process_ocr_result

ARTICLE = ('Điều 1. Bổ nhiệm bà Nhân Sự Thử, là Kỹ sư, nay giữ chức vụ Trưởng nhóm '
           'kể từ ngày 19/02/2026.\nCấp bậc: 3A\nĐiều 2. Thi hành.')


def ocr(header, *, line_height=20, width=1000):
    """Synthetic OCR text and word boxes, one row per text line, in text order."""
    text = f'{header}\nQUYẾT ĐỊNH\nVề việc bổ nhiệm\n{ARTICLE}'
    words, position = [], 0
    for row, line in enumerate(text.split('\n')):
        left = 40
        for token in line.split(' '):
            start = text.index(token, position)
            words.append({'text': token, 'confidence': 90.0, 'start': start, 'end': start + len(token),
                          'left': left, 'top': 30 + row * line_height * 2, 'width': len(token) * 10,
                          'height': line_height})
            left += len(token) * 10 + 10
            position = start + len(token)
    return text, words


def test_locates_header_line_even_when_handwritten_digits_are_garbled():
    text, words = ocr('Số: 1808 /QĐ-TMN Đà Nẵng, ngày2Š thang AA năm 2026')
    region = signing_region(text, words, image_size=(1000, 1400))
    assert region['method'] == 'header_date_line' and region['image_size'] == [1000, 1400]
    l, t, r, b = region['bbox']
    line = [w for w in words if w['top'] == 30]
    date_words = [w for w in line if w['text'] in ('Nẵng,', 'ngày2Š', 'thang', 'AA', 'năm', '2026')]
    assert l <= min(w['left'] for w in date_words) and r >= max(w['left'] + w['width'] for w in date_words)
    assert t < 30 < 30 + 20 < b and b - t < 100
    # The field itself stays empty: a located line is never a read value.
    parsed = extract_appointment(text, words=words)
    assert parsed.fields['ngay_ky'] is None and parsed.status == 'SUCCESS'


def test_box_is_mapped_back_to_original_pixels():
    text, words = ocr('Đà Nẵng, ngày 28 tháng 11 năm 2026')
    full = signing_region(text, words, image_size=(1000, 1400))
    half = signing_region(text, words, scale=2, image_size=(500, 700))
    assert half['bbox'] == [full['bbox'][0] // 2, full['bbox'][1] // 2,
                            -(-full['bbox'][2] // 2), -(-full['bbox'][3] // 2)]


@pytest.mark.parametrize('header', [
    'Đà Nẵng, tháng 11 năm 2026',                                       # no "ngày"
    'Đà Nẵng, ngày 28 tháng 11 năm 2026\nHà Nội, ngày 01 tháng 12 năm 2026',  # ambiguous
    'Số: 1808/QĐ-TMN',                                                   # no date line
])
def test_no_region_without_exactly_one_header_line(header):
    text, words = ocr(header)
    assert signing_region(text, words, image_size=(1000, 1400)) is None


def test_dates_inside_article_one_are_never_used():
    text, words = ocr('Số: 1808/QĐ-TMN')
    text = text.replace('kể từ ngày 19/02/2026', 'Đà Nẵng, ngày 19 tháng 02 năm 2026')
    assert signing_region(text, words, image_size=(1000, 1400)) is None


def test_rejects_missing_words_tall_boxes_and_lower_page():
    text, words = ocr('Đà Nẵng, ngày 28 tháng 11 năm 2026')
    assert signing_region(text, [], image_size=(1000, 1400)) is None
    assert signing_region(text, words, image_size=None) is None

    assert signing_region(text, [{**w, 'height': 400} for w in words], image_size=(1000, 1400)) is None
    low = [{**w, 'top': w['top'] + 900} for w in words]
    assert signing_region(text, low, image_size=(1000, 1400)) is None


def test_processing_stores_region_without_changing_fields_or_status():
    text, words = ocr('Số: 1808 /QĐ-TMN Đà Nẵng, ngày 2Š tháng AA năm 2026')
    image = Image.new('RGB', (1000, 1400), 'white')
    result = process_ocr_result(SimpleNamespace(text=text, confidence=90, words=words, scale=1), image=image)
    baseline = extract_appointment(text, words=words, image=image)
    assert result.fields == baseline.fields and result.status == baseline.status == 'SUCCESS'
    assert result.fields['ngay_ky'] is None and result.fields['ngay_hieu_luc'] == '2026-02-19'
    assert result.ocr_json['signing_region']['bbox']
    # Text-only processing (no image) stores an explicit "not located".
    assert process_ocr_result(SimpleNamespace(text=text, confidence=90, words=words)).ocr_json['signing_region'] is None


def test_other_document_types_have_no_signing_region():
    transfer = ('QUYẾT ĐỊNH\nVề việc điều chuyển công tác\nĐiều 1. Điều chuyển ông A.\nĐiều 2. Thi hành.')
    result = process_ocr_result(SimpleNamespace(text=transfer, confidence=90, words=[]))
    assert 'signing_region' not in result.ocr_json
