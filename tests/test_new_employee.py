import pytest
from app.new_employee_extractor import extract_new_employee

SOURCE='CHÀO MỪNG NHÂN SỰ MỚI\nANH: NGUYỄN VĂN KIỂM THỬ\nCHỨC VỤ: CHUYÊN VIÊN QA - QC\nNgày sinh: 01/01/1990\nNgày gia nhập Tân Minh Nhân: {joining}\nSĐT: 0901234567\nKinh nghiệm: 5 năm'


@pytest.mark.parametrize('joining',['20/11/2026','20-11-2026','20.11.2026','20 tháng 11 năm 2026'])
def test_three_fields_with_joining_date_context(joining):
    result=extract_new_employee(SOURCE.format(joining=joining))
    assert result.fields=={'ho_ten':'Nguyễn Văn Kiểm Thử','chuc_vu':'Chuyên viên QA - QC','ngay_gia_nhap':'2026-11-20'}
    assert result.status=='SUCCESS'
    assert '1990' not in result.source_text and '0901234567' not in result.source_text


@pytest.mark.parametrize('label',['CHỊ:','HỌ TÊN:','ANH:'])
def test_name_anchor_next_line(label):
    result=extract_new_employee(SOURCE.format(joining='20/11/2026').replace('ANH: NGUYỄN VĂN KIỂM THỬ',label+'\nNGUYỄN VĂN KIỂM THỬ'))
    assert result.fields['ho_ten']=='Nguyễn Văn Kiểm Thử'


def test_missing_join_date_never_uses_birthday():
    result=extract_new_employee(SOURCE.format(joining='không đọc được'))
    assert result.fields['ngay_gia_nhap'] is None and result.status=='REVIEW'


@pytest.mark.parametrize('other', [
    'Công tác tại: Dự án A từ ngày 19/10/2026',
    '\nCông tác tại: Dự án A\ntừ ngày 19/10/2026',
    '\n- Sinh ngày: 02/03/1990',
    'Công trình A từ ngày 19/10/2026',
])
def test_empty_joining_label_does_not_borrow_biography_date(other):
    result = extract_new_employee('Ngày gia nhập: ' + other)
    assert result.fields['ngay_gia_nhap'] is None and result.status == 'REVIEW'


def test_standalone_date_continues_explicit_joining_label():
    assert extract_new_employee('Ngày gia nhập:\n19/10/2026').fields['ngay_gia_nhap'] == '2026-10-19'


def test_unaccented_text_keeps_source_letters_and_requires_review():
    result=extract_new_employee('CHAO MUNG NHAN SU MOI\nHO TEN: NGUYEN VAN A\nCHUC VU: CHUYEN VIEN QA - QC\nNGAY GIA NHAP: 20/11/2026')
    assert result.fields['ho_ten']=='Nguyen Van A' and result.status=='REVIEW'


def test_does_not_invent_name_or_use_company():
    result=extract_new_employee('CHÀO MỪNG NHÂN SỰ MỚI\nCÔNG TY TÂN MINH NHÂN\nCHỨC VỤ: KỸ SƯ\nNgày gia nhập: 20/11/2026')
    assert result.fields['ho_ten'] is None and result.status=='REVIEW'


def test_conflicting_join_dates_and_invalid_calendar():
    for dates in ('20/11/2026 và 21/11/2026','31/02/2026'):
        result=extract_new_employee(SOURCE.format(joining=dates))
        assert result.fields['ngay_gia_nhap'] is None and result.status=='REVIEW'


def test_one_weak_business_token_requires_review_despite_strong_title():
    source = SOURCE.format(joining='20/11/2026').replace('CHUYÊN VIÊN', 'KỸ SW')
    words = [{'text':'CHÀO','confidence':99}, {'text':'SW','confidence':70}]
    result = extract_new_employee(source, ocr_words=words)
    assert result.status == 'REVIEW'
    assert any('confidence thấp trong trường' in warning for warning in result.warnings)
