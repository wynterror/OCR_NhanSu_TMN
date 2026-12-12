"""v0.6.10 re-read supplements: pure logic with a fake record/session (synthetic data only)."""
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest

from app import supplements
from app.supplements import SupplementConflict, SupplementError


class Session:
    def __init__(self):
        self.added = []

    def add(self, item):
        self.added.append(item)


def record(**overrides):
    base = dict(id='00000000-0000-0000-0000-000000000001', status='REVIEW', exported_at=None, ocr_json={},
                ho_ten='Người Giả Lập', chuc_vu='Kỹ sư', cap_bac=None, ngay_gia_nhap=None, ngay_sinh=None,
                chuyen_nganh=None, kinh_nghiem=None, cong_trinh_hien_tai='', ngay_bat_dau_cong_tac=None, so_dien_thoai='')
    base.update(overrides)
    return SimpleNamespace(**base)


def ocr_result(fields, review=None, profile=None, warnings=()):
    information = {'field_review': review or {}, 'profile': {'fields': profile or {}}}
    return SimpleNamespace(fields=fields, warnings=list(warnings), ocr_json={'employee_information': information})


FULL = {'ho_ten': 'Tên Khác', 'chuc_vu': 'Chức Khác', 'ngay_gia_nhap': None, 'ngay_sinh': '1990-01-02',
        'chuyen_nganh': 'Kỹ thuật Giả Lập', 'kinh_nghiem': '8 năm 6 tháng', 'cong_trinh_hien_tai': 'Dự án Giả Lập',
        'ngay_bat_dau_cong_tac': '2026-11-18', 'so_dien_thoai': '0912345678'}


def test_proposals_only_for_empty_fields_and_never_name_title_grade():
    rec = record(chuyen_nganh='Đã nhập tay', so_dien_thoai='0900000000')
    proposals, absent = supplements.build_proposals(rec, ocr_result(FULL))
    fields = [p['field'] for p in proposals]
    assert fields == ['ngay_sinh', 'kinh_nghiem', 'cong_trinh_hien_tai', 'ngay_bat_dau_cong_tac']
    assert not {'ho_ten', 'chuc_vu', 'cap_bac', 'chuyen_nganh', 'so_dien_thoai'} & set(fields)
    assert [a['field'] for a in absent] == ['ngay_gia_nhap']  # empty and no evidence on the image


def test_confidence_levels_follow_the_evidence():
    result = ocr_result(FULL, review={'kinh_nghiem': True},
                        profile={'cong_trinh_hien_tai': {'agreed': True, 'method': 'label', 'reads': {'general': 'Dự án Giả Lập'}},
                                 'chuyen_nganh': {'agreed': False}})
    levels = {p['field']: p['confidence'] for p in supplements.build_proposals(record(), result)[0]}
    assert levels['cong_trinh_hien_tai'] == 'HIGH' and levels['kinh_nghiem'] == 'REVIEW'
    assert levels['chuyen_nganh'] == 'REVIEW' and levels['ngay_sinh'] == 'FORMAT'


def test_mode_is_pending_once_accepted_or_exported():
    assert supplements.mode_for(record()) == 'direct'
    assert supplements.mode_for(record(status='VERIFIED')) == 'pending'
    assert supplements.mode_for(record(status='SUCCESS')) == 'pending'
    assert supplements.mode_for(record(exported_at=datetime.now(timezone.utc))) == 'pending'


def test_direct_apply_writes_only_selected_fields_and_audits():
    rec, session = record(), Session()
    assert supplements.apply(session, rec, {'ngay_sinh': '1990-01-02', 'kinh_nghiem': '8 năm 6 tháng'}) == 'direct'
    assert rec.ngay_sinh == date(1990, 1, 2) and rec.kinh_nghiem == '8 năm 6 tháng'
    assert rec.cong_trinh_hien_tai == '' and rec.ho_ten == 'Người Giả Lập'
    assert set(rec.ocr_json['supplements']['applied']) == {'ngay_sinh', 'kinh_nghiem'}
    assert [(e.action, e.field) for e in session.added] == [('supplement_applied', 'ngay_sinh'), ('supplement_applied', 'kinh_nghiem')]


def test_pending_apply_keeps_business_fields_empty_until_confirmed():
    rec, session = record(status='VERIFIED'), Session()
    assert supplements.apply(session, rec, {'so_dien_thoai': '0912345678'}, {'so_dien_thoai': {'confidence': 'FORMAT'}}) == 'pending'
    assert rec.so_dien_thoai == '' and rec.ocr_json['supplements']['pending']['so_dien_thoai']['value'] == '0912345678'
    supplements.review(session, rec, confirm=['so_dien_thoai'])
    assert rec.so_dien_thoai == '0912345678' and rec.status == 'VERIFIED'
    assert rec.ocr_json['supplements']['pending'] == {}
    assert [e.action for e in session.added] == ['supplement_pending', 'supplement_confirmed']


def test_discard_removes_pending_without_touching_fields():
    rec, session = record(status='SUCCESS'), Session()
    supplements.apply(session, rec, {'chuyen_nganh': 'Kỹ thuật Giả Lập'})
    supplements.review(session, rec, discard=['chuyen_nganh'])
    assert rec.chuyen_nganh is None and rec.ocr_json['supplements']['pending'] == {}
    assert session.added[-1].action == 'supplement_discarded'


def test_never_overwrites_and_rejects_invalid_values():
    with pytest.raises(SupplementConflict):
        supplements.apply(Session(), record(chuyen_nganh='Nhập tay'), {'chuyen_nganh': 'Khác'})
    for bad in ({'ho_ten': 'X'}, {'cap_bac': '2D'}, {'ngay_sinh': '1990-02-31'}, {'kinh_nghiem': 'x' * 101},
                {'so_dien_thoai': ''}, {'chuyen_nganh': 'a@b.vn'}, {}):
        with pytest.raises(SupplementError):
            supplements.apply(Session(), record(), bad)
    rec = record(status='VERIFIED')
    supplements.apply(Session(), rec, {'kinh_nghiem': '3 năm'})
    with pytest.raises(SupplementConflict):
        supplements.apply(Session(), rec, {'kinh_nghiem': '4 năm'})  # already pending
    rec.kinh_nghiem = 'Nhập tay sau đó'
    with pytest.raises(SupplementConflict):
        supplements.review(Session(), rec, confirm=['kinh_nghiem'])  # field filled meanwhile: no overwrite


def test_manual_edit_supersedes_pending_and_approval_clears_markers():
    rec, session = record(status='VERIFIED'), Session()
    supplements.apply(session, rec, {'kinh_nghiem': '3 năm'})
    rec.kinh_nghiem = '5 năm'
    supplements.after_edit(session, rec, {'kinh_nghiem'}, verified=True)
    assert rec.ocr_json['supplements']['pending'] == {} and session.added[-1].action == 'supplement_superseded'
    draft = record()
    supplements.apply(Session(), draft, {'ngay_sinh': '1990-01-02'})
    supplements.after_edit(Session(), draft, set(), verified=False)
    assert 'ngay_sinh' in draft.ocr_json['supplements']['applied']
    supplements.after_edit(Session(), draft, set(), verified=True)
    assert draft.ocr_json['supplements']['applied'] == {}
