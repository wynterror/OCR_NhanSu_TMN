from types import SimpleNamespace

import pytest

from app.employee_grade import RULES, GRADE_FIELDS, MAPPING_VERSION, classify_employee_grade, update_grade, ocr_title_evidence


@pytest.mark.parametrize('rule,title,grade', RULES)
def test_official_mapping_is_only_a_suggestion(rule, title, grade):
    result = classify_employee_grade(title, 'TRUSTED')
    assert result == dict(cap_bac=grade, grade_status='SUGGESTED', grade_source='TITLE_MAPPING',
                          matched_rule=rule, mapping_version=MAPPING_VERSION)


@pytest.mark.parametrize('title,grade', [
    ('Chuyên viên chính QS - Đấu thầu cơ điện', '3B'),
    ('Chuyên viên QA - QC', '4A'), ('Chuyên viên cấp cao QS', '2D'),
    ('CHỈ HUY TRƯỞNG', '2D'), (' Chỉ huy phó\nMEP ', '3A'),
    ('Nhân viên QA - QC', '5'), ('Nhân viên giám sát', '5'),
    ('Chuyên viên chính QA - QC', '3B'), ('Chỉ huy phó cơ điện', '3A'),
    ('Nhân viên bảo vệ', '6'), ('Giám sát chính', '4A'),
])
def test_specific_whole_phrase_precedes_generic(title, grade):
    assert classify_employee_grade(title, 'USER_REVIEWED')['cap_bac'] == grade


@pytest.mark.parametrize('title', [None, '', 'Giám đốc', 'Trợ lý', 'Trợ lý Tổng Giám đốc',
    'Giám sát', 'Hội đồng quản trị',
    'Chuyên viên cao cấp', 'Chuyên viênchính', 'Chỉ huy trưởng / Chuyên viên chính',
    'Thành viên Ban Trợ lý', 'Cán bộ nhân viên giám sát',
    'Hỗ trợ trưởng phòng', '10 năm kinh nghiệm', 'Chi huy truong'])
def test_unknown_ambiguous_or_indirect_roles_require_review(title):
    result = classify_employee_grade(title, 'TRUSTED')
    assert result['cap_bac'] is None and result['grade_status'] == 'REVIEW'


@pytest.mark.parametrize('evidence', [None, 'SUCCESS', 'CONFIRMED', '', 0])
def test_unsupported_evidence_states_cannot_create_a_grade(evidence):
    assert classify_employee_grade('Chỉ huy trưởng', evidence)['cap_bac'] is None


@pytest.mark.parametrize('title,grade', [
    ('Nhân viên QA - QC', '5'), ('Chỉ huy trưởng', '2D'),
    ('Chỉ huy phó cơ điện', '3A'), ('Quản lý dự án Cơ điện', '2C'),
])
def test_displayed_review_title_gets_only_a_suggestion(title, grade):
    row = record(chuc_vu=title)
    result = update_grade(row, previous_title='', evidence='REVIEW')
    assert result['cap_bac'] == row.cap_bac == grade
    assert result['grade_status'] == row.grade_status == 'SUGGESTED'


def test_unknown_ruleset_is_not_silently_mapped():
    assert classify_employee_grade('Chỉ huy trưởng', 'TRUSTED', 'unapproved')['cap_bac'] is None


@pytest.mark.parametrize('region,review,expected', [(True,False,'TRUSTED'),(False,False,'REVIEW'),(True,True,'REVIEW'),(None,False,'REVIEW'),(True,None,'REVIEW')])
def test_ocr_grade_requires_verified_spatial_region_and_title(region,review,expected):
    assert ocr_title_evidence({'employee_information':{'region':{'is_verified':region},'field_review':{'chuc_vu':review}}})==expected


def record(**values):
    return SimpleNamespace(**{**dict.fromkeys(GRADE_FIELDS), 'chuc_vu':'Chỉ huy trưởng', **values})


def test_manual_override_survives_title_change_and_ocr_rerun_requires_reconfirmation():
    row = record()
    update_grade(row, previous_title='', selected='3B', confirm='manual')
    assert row.cap_bac == '3B' and row.grade_status == 'CONFIRMED'
    row.chuc_vu = 'Chuyên viên QA - QC'
    proposal = update_grade(row, previous_title='Chỉ huy trưởng', evidence='REVIEW')
    assert proposal['cap_bac'] == '4A' and proposal['grade_status'] == 'SUGGESTED'
    assert (row.cap_bac, row.grade_source, row.grade_status) == ('3B', 'MANUAL', 'REVIEW')
    update_grade(row, previous_title=row.chuc_vu)
    assert row.cap_bac == '3B' and row.grade_status == 'REVIEW'


def test_mapped_confirmation_invalidates_on_title_change():
    row = record()
    update_grade(row, previous_title='', selected='2D', confirm='suggestion')
    row.chuc_vu = 'Chuyên viên chính QS'
    suggestion = update_grade(row, previous_title='Chỉ huy trưởng')
    assert row.cap_bac == '2D' and row.grade_status == 'REVIEW'
    assert suggestion['cap_bac'] == '3B' and suggestion['grade_status'] == 'SUGGESTED'


def test_mismatched_or_missing_confirmation_rejected_and_same_title_preserves():
    row = record()
    with pytest.raises(ValueError):
        update_grade(row, previous_title='', selected='6', confirm='suggestion')
    update_grade(row, previous_title='', selected='2D', confirm='suggestion')
    update_grade(row, previous_title=row.chuc_vu)
    assert row.grade_status == 'CONFIRMED'
