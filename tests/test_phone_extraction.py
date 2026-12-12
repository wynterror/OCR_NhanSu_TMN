"""Synthetic parser regressions; never embed personnel data from Data/anh.jpg."""
import unicodedata

import pytest

from app.parser import extract_article_1

ARTICLE = ('Điều 1. Điều chuyển công tác đối với ông Nhân Sự Kiểm Thử, '
           'sinh ngày 16/04/2003, là Nhân viên QS tại công trình Dự Án A – 2025, '
           'nay đến làm Nhân viên QS tại công trình Dự Án B – 2026 kể từ ngày 20/11/2026.')


def document(contact='', following='Điều 2. Tổ chức thực hiện. Điều 3. Thi hành.'):
    return ARTICLE + '\n' + contact + '\n' + following


@pytest.mark.parametrize('label', ['SĐT', 'SDT', 'Số điện thoại', 'Điện thoại', 'Phone', 'Tel'])
@pytest.mark.parametrize('separator', [' ', '\n'])
def test_phone_labels_same_or_next_line(label, separator):
    result = extract_article_1(document(label + ':' + separator + '0901 234 567'))
    assert result.fields['so_dien_thoai'] == '0901234567'
    assert result.status == 'SUCCESS'


@pytest.mark.parametrize(('source', 'expected'), [
    ('0901234567', '0901234567'), ('0901.234.567', '0901234567'),
    ('0901-234-567', '0901234567'), ('+84 901 234 567', '+84901234567'),
    ('+84.901.234.567', '+84901234567'), ('(024) 1234 5678', '02412345678'),
])
def test_phone_formatting_preserves_digits(source, expected):
    result = extract_article_1(document('SĐT: ' + source))
    assert result.fields['so_dien_thoai'] == expected


def test_no_phone_is_null_and_does_not_use_dates():
    result = extract_article_1(document())
    assert result.fields['so_dien_thoai'] is None
    assert result.fields['ngay_dieu_chuyen'] == '2026-11-20'
    assert result.status == 'SUCCESS'


@pytest.mark.parametrize('outside', [
    'Điều 2. SĐT: 0901234567. Điều 3. Thi hành.',
    'Điều 3. SĐT: 0901234567.',
    'Nơi nhận:\nSĐT: 0901234567\nGIÁM ĐỐC',
])
def test_phone_outside_article_1_is_ignored(outside):
    result = extract_article_1(document(following=outside))
    assert result.fields['so_dien_thoai'] is None


@pytest.mark.parametrize('bad', ['090123456', '090123456789', 'O901234567', '16/04/2003', '20-11-2026'])
def test_incomplete_or_uncertain_phone_requires_review(bad):
    result = extract_article_1(document('SĐT: ' + bad))
    assert result.fields['so_dien_thoai'] is None
    assert result.status == 'REVIEW'


def test_two_different_labeled_numbers_are_ambiguous():
    result = extract_article_1(document('SĐT: 0901234567\nTel: 0987654321'))
    assert result.fields['so_dien_thoai'] is None
    assert result.status == 'REVIEW'


def test_ocr_accent_variants_split_projects_without_guessing_values():
    source = document('SĐT: 0901234567').replace('nay đến làm', 'nay đên làm').replace('kể từ ngày', 'kê từ ngày')
    result = extract_article_1(unicodedata.normalize('NFD', source))
    assert result.fields['cong_trinh_hien_tai'] == 'Dự Án A – 2025'
    assert result.fields['cong_trinh_dieu_chuyen'] == 'Dự Án B – 2026'
    assert result.fields['ngay_dieu_chuyen'] == '2026-11-20'


def test_contact_after_date_is_inside_article_1_and_email_is_its_own_field():
    result = extract_article_1(document('SĐT:\n0901 234 567\nEmail: synthetic@example.invalid'))
    assert result.fields['so_dien_thoai'] == '0901234567'
    assert len(result.fields) == 8
    assert result.fields['email'] == 'synthetic@example.invalid'
    # The stored Article 1 text still never carries the address.
    assert '@' not in result.article1_text


def test_no_article_1_returns_only_null_fields():
    result = extract_article_1('SĐT: 0901234567\nĐiều 2. Nội dung khác.')
    assert len(result.fields) == 8
    assert all(value is None for value in result.fields.values())
    assert result.status == 'REVIEW'


def test_low_confidence_phone_digits_require_review():
    text = document('SĐT: 0901234567')
    start = text.index('0901234567')
    result = extract_article_1(text, ocr_words=[{'start': start, 'end': start + 10, 'confidence': 30.0}])
    assert result.fields['so_dien_thoai'] == '0901234567'
    assert result.status == 'REVIEW'


def test_wrapped_project_names_and_transfer_phrase():
    text = document('SĐT: 0901234567').replace('Dự Án A', 'Dự Án\nA').replace('Dự Án B', 'Dự\nÁn B').replace('nay đến làm', 'chuyển đến công tác')
    result = extract_article_1(text)
    assert result.fields['cong_trinh_hien_tai'] == 'Dự Án A – 2025'
    assert result.fields['cong_trinh_dieu_chuyen'] == 'Dự Án B – 2026'
    assert result.status == 'SUCCESS'


def test_prose_reference_is_not_an_article_heading():
    result = extract_article_1('Thực hiện theo Điều 1. SĐT: 0901234567. Điều 2. Nội dung khác.')
    assert all(value is None for value in result.fields.values())
    assert result.status == 'REVIEW'
