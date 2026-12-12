"""Transfer Article 1: role/project boundaries, dates and contact (synthetic data only)."""
import unicodedata

from app.parser import extract_article_1

HEAD = 'QUYẾT ĐỊNH\nVề việc điều chuyển công tác đối với ông Trần Văn Mẫu\nQUYẾT ĐỊNH:\n'
BODY = ('Điều 1. Điều chuyển vị trí công tác đối với ông Trần Văn Mẫu, sinh ngày\n'
        '02/03/1980, là Chỉ huy phó tại công trình Khu Thử Nghiệm Một – 2026, nay đến\n'
        'làm Chỉ huy phó tại Cụm công trình Thử Nghiệm Hai Bắc Nam kể từ ngày\n'
        '15/12/2026.\n')
TAIL = 'Điều 2. Ông Trần Văn Mẫu nhận nhiệm vụ tại Cụm công trình Khác từ ngày 01/01/2027;\n'


def run(body=BODY, contact='SĐT: 0901 234 567\nEmail: mau.tv@example.invalid\n'):
    return extract_article_1(HEAD + body + contact + TAIL)


def test_all_article_1_fields_with_identical_roles_and_distinct_projects():
    r = run()
    assert r.fields == {
        'ho_ten': 'Trần Văn Mẫu', 'chuc_vu': 'Chỉ huy phó', 'so_dien_thoai': '0901234567',
        'cong_trinh_hien_tai': 'Khu Thử Nghiệm Một – 2026',
        'cong_trinh_dieu_chuyen': 'Cụm công trình Thử Nghiệm Hai Bắc Nam',
        'ngay_dieu_chuyen': '2026-12-15', 'chuc_vu_cu': 'Chỉ huy phó', 'email': 'mau.tv@example.invalid',
    }
    assert r.status == 'SUCCESS'
    assert '@' not in r.article1_text


def test_birth_date_and_article_2_are_never_the_transfer_date_or_project():
    r = run()
    assert r.fields['ngay_dieu_chuyen'] not in ('1980-03-02', '2027-01-01')
    assert 'Khác' not in (r.fields['cong_trinh_dieu_chuyen'] or '')
    assert 'Điều 2' not in r.article1_text


def test_distinct_current_and_destination_roles():
    body = BODY.replace('là Chỉ huy phó', 'là Kỹ sư giám sát').replace('làm Chỉ huy phó', 'làm Chỉ huy trưởng')
    r = run(body)
    assert (r.fields['chuc_vu_cu'], r.fields['chuc_vu']) == ('Kỹ sư giám sát', 'Chỉ huy trưởng')


def test_role_words_that_fold_to_tai_do_not_split_the_role():
    body = BODY.replace('làm Chỉ huy phó tại', 'làm Kế toán tài chính tại')
    r = run(body)
    assert r.fields['chuc_vu'] == 'Kế toán tài chính'
    assert r.fields['cong_trinh_dieu_chuyen'] == 'Cụm công trình Thử Nghiệm Hai Bắc Nam'


def test_destination_with_cong_trinh_prefix_keeps_previous_shape():
    r = run(BODY.replace('tại Cụm công trình Thử Nghiệm Hai', 'tại công trình Thử Nghiệm Hai'))
    assert r.fields['cong_trinh_dieu_chuyen'] == 'Thử Nghiệm Hai Bắc Nam'


def test_missing_email_is_null_not_guessed_and_record_still_parses():
    r = run(contact='SĐT: 0901 234 567\n')
    assert r.fields['email'] is None
    assert r.status == 'SUCCESS'


def test_unreadable_email_is_flagged_not_repaired():
    r = run(contact='SĐT: 0901 234 567\nEmail: mau.tv example invalid\n')
    assert r.fields['email'] is None
    assert any('Email' in warning for warning in r.warnings)
    assert r.status == 'REVIEW'


def test_lost_accents_in_project_are_kept_as_read_not_corrected():
    body = BODY.replace('Cụm công trình Thử Nghiệm Hai Bắc Nam', 'Cum cong trinh Thu Nghiem Hai Bac Nam')
    r = run(body)
    assert r.fields['cong_trinh_dieu_chuyen'] == 'Cum cong trinh Thu Nghiem Hai Bac Nam'


def test_article_1_broken_over_many_lines_and_nfd_text():
    body = BODY.replace(', là ', ',\nlà\n').replace(' tại ', '\ntại\n').replace(' kể từ ', '\nkể\ntừ ')
    r = extract_article_1(unicodedata.normalize('NFD', HEAD + body + 'SĐT: 0901 234 567\n' + TAIL))
    assert r.fields['cong_trinh_hien_tai'] == 'Khu Thử Nghiệm Một – 2026'
    assert r.fields['cong_trinh_dieu_chuyen'] == 'Cụm công trình Thử Nghiệm Hai Bắc Nam'
    assert r.fields['chuc_vu'] == r.fields['chuc_vu_cu'] == 'Chỉ huy phó'
    assert r.fields['ngay_dieu_chuyen'] == '2026-12-15'
