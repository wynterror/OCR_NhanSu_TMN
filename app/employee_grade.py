"""Versioned title mapping, separate from OCR and human confirmation.

Only explicitly supported titles may produce a suggestion. No image features,
name dictionaries, accent repair or approximate matching are used here.
"""
from __future__ import annotations

import re
import unicodedata

MAPPING_VERSION = 'tmn-grade-v2'
GRADE_CODES = ('1', '2A', '2B', '2C', '2D', '3A', '3B', '4A', '5', '6')
GRADE_FIELDS = ('cap_bac', 'grade_status', 'grade_source', 'matched_rule', 'mapping_version')
# Specific roles precede their generic substrings. Organizational groups require
# an exact title; their members are not automatically assigned the group's grade.
RULES = (
    ('PHO_TONG_GIAM_DOC', 'phó tổng giám đốc', '1'),
    ('TONG_GIAM_DOC', 'tổng giám đốc', '1'),
    ('BAN_TRO_LY', 'ban trợ lý', '2A'),
    ('BAN_GIAM_DOC_DIEU_HANH', 'ban giám đốc điều hành', '2A'),
    ('GIAM_DOC_DU_AN', 'giám đốc dự án', '2B'),
    ('GIAM_DOC_CHIEN_LUOC', 'giám đốc chiến lược', '2B'),
    ('QUAN_LY_DU_AN', 'quản lý dự án', '2C'),
    ('TRUONG_PHONG', 'trưởng phòng', '2C'),
    ('TRUONG_BAN', 'trưởng ban', '2C'),
    ('CHI_HUY_TRUONG', 'chỉ huy trưởng', '2D'),
    ('PHO_PHONG', 'phó phòng', '2D'),
    ('PHO_BAN', 'phó ban', '2D'),
    ('THU_KY_TGD', 'thư ký tgđ', '2D'),
    ('CHUYEN_VIEN_CAP_CAO', 'chuyên viên cấp cao', '2D'),
    ('TRUONG_BO_PHAN', 'trưởng bộ phận', '3A'),
    ('CHI_HUY_PHO', 'chỉ huy phó', '3A'),
    ('CHUYEN_VIEN_CHINH', 'chuyên viên chính', '3B'),
    ('TRUONG_NHOM', 'trưởng nhóm', '3B'),
    ('CHUYEN_VIEN', 'chuyên viên', '4A'),
    ('GIAM_SAT_CHINH', 'giám sát chính', '4A'),
    ('CAN_BO_NHAN_VIEN', 'cán bộ nhân viên', '5'),
    ('NHAN_VIEN_BAO_VE', 'nhân viên bảo vệ', '6'),
    ('BAO_VE', 'bảo vệ', '6'),
    ('NHAN_VIEN_LAI_XE', 'nhân viên lái xe', '6'),
    ('TAP_VU', 'tạp vụ', '6'),
    ('LAI_XE', 'lái xe', '6'),
    ('TO_TRUONG_TAY_NGHE_CAO', 'tổ trưởng tay nghề cao', '6'),
    ('NHAN_VIEN', 'nhân viên', '5'),
)


def classify_employee_grade(job_title, evidence_status, ruleset_version=MAPPING_VERSION):
    result = dict(cap_bac=None, grade_status='REVIEW', grade_source=None,
                  matched_rule=None, mapping_version=ruleset_version)
    # The displayed title can match a rule while the OCR evidence still needs
    # review. The mapping only suggests a grade; confirmation is a separate action.
    if ruleset_version != MAPPING_VERSION or evidence_status not in ('VERIFIED', 'TRUSTED', 'USER_REVIEWED', 'REVIEW'):
        return result
    if not isinstance(job_title, str) or len(job_title) > 250:
        return result
    title = ' '.join(unicodedata.normalize('NFC', job_title).casefold().split()).strip(' .')
    if not title or 'hội đồng quản trị' in title:
        return result
    matches = []
    for rule, phrase, grade in RULES:
        for match in re.finditer(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', title):
            if any(start <= match.start() and match.end() <= end for start, end, *_ in matches):
                continue
            if (grade == '2A' or rule == 'CAN_BO_NHAN_VIEN') and title != phrase:
                continue
            if rule == 'NHAN_VIEN' and match.start() != 0:
                continue
            if rule == 'CHUYEN_VIEN' and re.match(r'\s+(?:cao|cấp|chính)\b', title[match.end():]):
                continue
            matches.append((match.start(), match.end(), rule, grade))
    # A role mentioned after "trợ lý", "hỗ trợ", etc. is not the person's role.
    if not matches or min(m[0] for m in matches) != 0 or len({m[3] for m in matches}) != 1:
        return result
    _, _, rule, grade = matches[0]
    return dict(cap_bac=grade, grade_status='SUGGESTED', grade_source='TITLE_MAPPING',
                matched_rule=rule, mapping_version=MAPPING_VERSION)


def current_grade(record):
    return {key: getattr(record, key, None) for key in GRADE_FIELDS}


def ocr_title_evidence(ocr_json):
    information = (ocr_json or {}).get('employee_information') or {}
    return 'TRUSTED' if ((information.get('region') or {}).get('is_verified') is True
        and information.get('field_review', {}).get('chuc_vu') is False) else 'REVIEW'


def update_grade(record, *, previous_title, selected=None, confirm=None, evidence='USER_REVIEWED'):
    """Server-owned transition. A manual selection survives title/OCR changes.

    confirm is an explicit user action ('suggestion'/'manual'), never a client
    supplied status/source. Changing a confirmed title invalidates confirmation.
    """
    suggestion = classify_employee_grade(record.chuc_vu, evidence)
    changed = previous_title != record.chuc_vu
    if confirm:
        if not (record.chuc_vu or '').strip():
            raise ValueError('Kiểm tra chức vụ trước khi xác nhận cấp bậc.')
        if selected not in GRADE_CODES:
            raise ValueError('Chọn cấp bậc hợp lệ trước khi xác nhận.')
        if confirm == 'suggestion' and selected != suggestion['cap_bac']:
            raise ValueError('Đề xuất đã thay đổi. Kiểm tra lại chức vụ và cấp bậc.')
        values = dict(suggestion if confirm == 'suggestion' else
                      dict(cap_bac=selected, grade_source='MANUAL', matched_rule=None, mapping_version=MAPPING_VERSION))
        values['grade_status'] = 'CONFIRMED'
    elif record.cap_bac and (record.grade_source == 'MANUAL' or record.grade_status in ('CONFIRMED', 'REVIEW')):
        values = current_grade(record)
        if changed:
            values['grade_status'] = 'REVIEW'
    else:
        values = suggestion
    for key, value in values.items():
        setattr(record, key, value)
    return suggestion
