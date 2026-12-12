from types import SimpleNamespace

import pytest
from PIL import Image

from app.document_processing import process_ocr_result
from app.employee_grade import classify_employee_grade, ocr_title_evidence
from app.employee_prominent import locate_pair, locate_role_anchored_pair, read_prominent_pair
from app.employee_region import contained
from app.employee_roi_ocr import read_roi
from tests.test_employee_spatial import words


HEADING = 'CHAO MUNG NHAN SU MOI'
NAME = 'Chị Nguyễn Minh Hòa'
TITLE = 'Chỉ huy trưởng'
BIO = 'Sinh ngày: 02/03/1990'


def layout(x=25, y=30):
    return (words(HEADING, x, y) + words(NAME, x, y + 55, 24)
            + words(TITLE, x + 14, y + 88) + words(BIO, x, y + 140)
            + words('Công tác tại: Dự án A từ ngày 19/10/2026', x, y + 167)
            + words('Chị Hòa cùng chào mừng gia đình', x, y + 260))


@pytest.mark.parametrize('x,y', [(25, 30), (220, 134), (330, 270)])
def test_localizes_identity_below_heading_before_biography(x, y):
    tokens = layout(x, y)
    boxes = locate_pair(tokens, (1000, 720))
    assert boxes is not None and boxes['ho_ten'][3] == boxes['chuc_vu'][1]
    assert all(contained(w, boxes['ho_ten']) for w in words(NAME, x, y + 55, 24))
    assert all(contained(w, boxes['chuc_vu']) for w in words(TITLE, x + 14, y + 88))
    assert boxes['chuc_vu'][3] < y + 140


@pytest.mark.parametrize('tokens', [
    words(HEADING, 20, 30) + words(NAME, 20, 85) + words(BIO, 20, 115),
    words(NAME, 20, 85) + words(TITLE, 20, 118) + words(BIO, 20, 160),
    words(HEADING, 20, 30) + words(NAME, 20, 85) + words('Cùng chào mừng gia đình', 20, 118) + words(BIO, 20, 160),
    words(HEADING, 20, 30) + words(BIO, 20, 160) + words(NAME, 20, 250) + words(TITLE, 20, 280),
    words(HEADING, 20, 30) + words(NAME, 20, 85) + words(TITLE, 330, 118) + words(BIO, 20, 160),
])
def test_never_pairs_unproven_regions(tokens):
    assert locate_pair(tokens, (1000, 720)) is None


@pytest.mark.parametrize('title_variant,weak,expected_grade', [
    (TITLE, False, '2D'), ('Chỉ huy phó', False, None), (TITLE, True, None),
])
def test_image_pipeline_requires_both_readings_and_leaves_join_date_null(monkeypatch, title_variant, weak, expected_grade):
    tokens = layout()
    def read(_image, box, *, mode, **_):
        if mode == 'white':
            return words('Chị sai 9', box[0] + 2, box[1] + 2, 15)
        if mode == 'gray':
            return []
        result = words(title_variant if mode.endswith('2x') else TITLE, box[0] + 2, box[1] + 2, 15)
        if weak and mode.endswith('2x'):
            result[-1]['confidence'] = 20
        return result

    monkeypatch.setattr('app.employee_roi_ocr.read_roi', read)
    general = SimpleNamespace(text='\n'.join((HEADING, NAME, TITLE, BIO, 'Công tác tại: Dự án A từ ngày 19/10/2026')),
                              words=tokens, scale=1, confidence=85, seconds=0, language='vie+eng')
    with Image.new('RGB', (1000, 720), 'navy') as image:
        result = process_ocr_result(general, image=image, image_height=720)
    assert result.classification.document_type == 'NEW_EMPLOYEE'
    assert result.status == 'REVIEW'
    core = {k: result.fields[k] for k in ('ho_ten', 'chuc_vu', 'ngay_gia_nhap')}
    assert core == {'ho_ten': None, 'chuc_vu': TITLE if expected_grade else None, 'ngay_gia_nhap': None}
    # Biography: birth date and "từ ngày" are kept apart; "từ ngày" never becomes the joining date.
    assert result.fields['ngay_sinh'] == '1990-03-02' and result.fields['ngay_bat_dau_cong_tac'] == '2026-10-19'
    # The stubbed line reads never confirm the place, so it stays as read and is flagged.
    assert result.fields['cong_trinh_hien_tai'] == 'Dự án A'
    evidence = result.ocr_json['employee_information']
    assert evidence['field_review']['cong_trinh_hien_tai'] is True
    assert evidence['region']['detection_method'] == 'prominent_lines'
    assert evidence['roi_ocr_passes'] == 4 + evidence['profile']['line_ocr_passes'] and evidence['field_review']['ho_ten']
    grade = classify_employee_grade(result.fields['chuc_vu'], ocr_title_evidence(result.ocr_json))
    assert grade['cap_bac'] == expected_grade
    assert grade['grade_status'] == ('SUGGESTED' if expected_grade else 'REVIEW')


def test_preprocessing_inverts_core_without_promoting_cyan_glow(monkeypatch):
    def capture(pixels, **_):
        assert pixels.getpixel((16, 16)) == 255 and pixels.getpixel((17, 16)) == 0
        return {'text': []}
    monkeypatch.setattr('app.employee_roi_ocr.pytesseract.image_to_data', capture)
    with Image.new('RGB', (2, 1), (70, 255, 255)) as image:
        image.putpixel((1, 0), (230, 255, 255))
        assert read_roi(image, (0, 0, 2, 1), mode='red_core', language='vie', profile='fast') == []


def test_crop_coordinates_clip_synthetic_padding_but_reject_detached_boxes(monkeypatch):
    def capture(_pixels, **_):
        return {'text':['Kiểm', 'Nhiễu'], 'left':[26, 1], 'top':[15, 1],
                'width':[30, 10], 'height':[20, 10], 'conf':[95, 90]}
    monkeypatch.setattr('app.employee_roi_ocr.pytesseract.image_to_data', capture)
    with Image.new('RGB', (200, 150), 'navy') as image:
        result=read_roi(image, (20, 40, 120, 90), mode='red_core', language='vie', profile='fast')
    assert len(result)==1 and result[0]['text']=='Kiểm'
    assert result[0]['top']==40 and result[0]['height']==19


def role_anchor_tokens(*, role_x=75):
    return (words('CHAO MUNG NHAN Mol', 120, 20)
            + words(TITLE, role_x, 122, 24)
            + words(BIO, 20, 180)
            + words('Công tác tại: Dự án A từ ngày 19/10/2026', 20, 207)
            + words(NAME, 20, 310))


def test_role_crop_recovery_does_not_consume_biography_or_invent_name():
    tokens = role_anchor_tokens()
    size = (920, 620)
    boxes = locate_role_anchored_pair(tokens, size)
    assert boxes is not None
    assert boxes['ho_ten'][3] == boxes['chuc_vu'][1]
    assert boxes['chuc_vu'][3] < 180
    assert all(contained(word, boxes['chuc_vu']) for word in words(TITLE, 75, 122, 24))
    assert not any(contained(word, boxes['ho_ten']) for word in words(NAME, 20, 310))

    calls = []

    def read(box, mode, language, psm, profile):
        calls.append((box, mode, language, psm, profile))
        if box == boxes['ho_ten']:
            return []
        return words(TITLE, 75, 122, 24)

    with Image.new('RGB', size, 'navy') as image:
        region, candidates, accepted, field_boxes = read_prominent_pair(image, tokens, read)
    assert region.is_verified and region.detection_method == 'prominent_role_anchor'
    assert accepted == {'ho_ten': False, 'chuc_vu': True}
    assert field_boxes == boxes
    assert len(calls) == 4 and {c['ocr_config']['preprocessing'] for c in candidates} == {'white', 'gray'}
    assert all(c['value'] == TITLE and c['roi_bbox'] == boxes['chuc_vu'] for c in candidates)


@pytest.mark.parametrize('tokens', [
    role_anchor_tokens(role_x=480),
    words('CHAO MUNG ANH CHI', 120, 20) + role_anchor_tokens()[4:],
    words(HEADING, 100, 20) + words(TITLE, 75, 122, 24) + words(BIO, 20, 180),
    words(HEADING, 100, 20) + words(NAME, 75, 122, 24) + words(BIO, 20, 180)
    + words('Công tác tại: Dự án A', 20, 210),
])
def test_role_anchor_fallback_requires_same_column_heading_and_biography(tokens):
    assert locate_role_anchored_pair(tokens, (920, 620)) is None
