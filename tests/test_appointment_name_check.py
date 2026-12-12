"""Article-1 name consistency check. Synthetic names only; OCR re-reads are faked."""
from types import SimpleNamespace

import pytest
from PIL import Image

import app.appointment_name_check as check
from app.document_processing import process_ocr_result

RIGHT, WRONG = 'Trần Văn Thinh', 'Trần Văn Thỉnh'   # differ only by a hook above "i"


def document(article_name, others):
    header = f'QUYẾT ĐỊNH\nVề việc bổ nhiệm ông {others[0]}\nCăn cứ hồ sơ của ông {others[1]}'
    text = (f'Số: 12/QĐ-TST\nĐà Nẵng, ngày 01 tháng 11 năm 2026\n{header}\n'
            f'Điều 1. Bổ nhiệm ông {article_name}, là Kỹ sư, nay giữ chức vụ Trưởng nhóm kể từ ngày 02/11/2026.\n'
            f'Cấp bậc: 3B\nĐiều 2. Ông {others[2]} chịu trách nhiệm.\nĐiều 3. Ông {others[3]} thi hành.')
    words, position = [], 0
    for row, line in enumerate(text.split('\n')):
        left = 40
        for token in line.split(' '):
            start = text.index(token, position)
            words.append({'text': token, 'confidence': 90.0, 'start': start, 'end': start + len(token),
                          'left': left, 'top': 30 + row * 50, 'width': len(token) * 12, 'height': 24})
            left += len(token) * 12 + 10
            position = start + len(token)
    return SimpleNamespace(text=text, words=words, confidence=90, scale=1)


@pytest.fixture
def image():
    with Image.new('RGB', (1400, 800), 'white') as value:
        yield value


def fake_reads(monkeypatch, *spellings):
    calls = []
    def reread(image, box, mode, psm, timeout):
        calls.append((mode, psm, box))
        value = spellings[len(calls) - 1]
        return ['ông', *value.split(), 'là'] if value else []
    monkeypatch.setattr(check, '_reread', reread)
    return calls


def test_consistent_name_is_untouched_without_extra_ocr(monkeypatch, image):
    calls = fake_reads(monkeypatch)
    fields = {'ho_ten': RIGHT}
    evidence, warning = check.check_article1_name(document(RIGHT, [RIGHT] * 4), image, fields)
    assert fields['ho_ten'] == RIGHT and warning is None and calls == []
    assert evidence['decision'] == 'article1_consistent_or_majority'


def test_minority_article1_spelling_is_reread_and_changed_only_with_unanimous_agreement(monkeypatch, image):
    calls = fake_reads(monkeypatch, RIGHT, RIGHT, RIGHT)
    fields = {'ho_ten': WRONG}
    evidence, warning = check.check_article1_name(document(WRONG, [RIGHT] * 4), image, fields)
    assert fields['ho_ten'] == RIGHT and warning == check.CHANGED_WARNING
    assert evidence['decision'] == 'changed_to_reread_and_document_majority'
    assert [c[:2] for c in calls] == list(check.VARIANTS)
    # The re-read box is the Article-1 occurrence (row 5 of the synthetic page).
    assert all(c[2][1] == 30 + 5 * 50 for c in calls)


@pytest.mark.parametrize('reads', [(RIGHT, WRONG, RIGHT), (RIGHT, RIGHT, None), (WRONG, WRONG, WRONG)])
def test_disagreeing_or_failed_rereads_keep_the_article1_value_and_require_review(monkeypatch, image, reads):
    fake_reads(monkeypatch, *reads)
    fields = {'ho_ten': WRONG}
    evidence, warning = check.check_article1_name(document(WRONG, [RIGHT] * 4), image, fields)
    assert fields['ho_ten'] == WRONG and warning == check.CONFLICT_WARNING
    assert evidence['decision'] == 'conflict_kept_article1'


@pytest.mark.parametrize('others', [[WRONG, RIGHT, RIGHT, WRONG],   # tie: no strict majority
                                    [RIGHT, WRONG, WRONG, WRONG]])  # Article-1 spelling is the majority
def test_no_trigger_without_a_strict_majority_against_article1(monkeypatch, image, others):
    calls = fake_reads(monkeypatch)
    fields = {'ho_ten': WRONG}
    evidence, warning = check.check_article1_name(document(WRONG, others), image, fields)
    assert fields['ho_ten'] == WRONG and warning is None and calls == []


def test_a_real_hook_is_never_removed_when_the_document_agrees_with_it(monkeypatch, image):
    calls = fake_reads(monkeypatch)
    fields = {'ho_ten': WRONG}
    check.check_article1_name(document(WRONG, [WRONG] * 4), image, fields)
    assert fields['ho_ten'] == WRONG and calls == []


def test_different_base_letters_are_never_adopted(monkeypatch, image):
    fake_reads(monkeypatch, 'Trần Văn Thanh', 'Trần Văn Thanh', 'Trần Văn Thanh')
    fields = {'ho_ten': WRONG}
    _, warning = check.check_article1_name(document(WRONG, [RIGHT] * 4), image, fields)
    assert fields['ho_ten'] == WRONG and warning == check.CONFLICT_WARNING


def test_no_image_means_no_check():
    assert check.check_article1_name(document(WRONG, [RIGHT] * 4), None, {'ho_ten': WRONG}) == (None, None)


def test_pipeline_marks_review_records_evidence_and_keeps_other_fields(monkeypatch, image):
    fake_reads(monkeypatch, RIGHT, RIGHT, RIGHT)
    ocr = document(WRONG, [RIGHT] * 4)
    result = process_ocr_result(ocr, image=image)
    assert result.classification.document_type == 'APPOINTMENT_DECISION'
    assert result.fields['ho_ten'] == RIGHT and result.status == 'REVIEW'
    assert check.CHANGED_WARNING in result.warnings
    assert (result.fields['chuc_vu_moi'], result.fields['cap_bac'], result.fields['ngay_ky'], result.fields['ngay_hieu_luc']) == \
           ('Trưởng nhóm', '3B', '2026-11-01', '2026-11-02')
    assert result.ocr_json['name_check']['decision'] == 'changed_to_reread_and_document_majority'
    assert result.metrics['name_rereads'] == 3
    assert result.ocr_json['fields']['ho_ten'] == RIGHT
