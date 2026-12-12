import pytest
from app.document_classifier import classify_document, TRANSFER, NEW_EMPLOYEE, UNKNOWN


@pytest.mark.parametrize('title',[
    'Về việc điều chuyển công tác đối với ông Phan Huỳnh Quang',
    'Về việc điều chuyển công tác đối với bà Trần Thị B',
    'VE VIEC DIEU CHUYEN CONG TAC DOI VOI ONG NGUYEN VAN A',
    'Về việc điều chuyển\ncông tác đối với\nông Nhân Sự Kiểm Thử',
    'Về  việc   điều chuyẽn công tác',
    'Ve viec dieu chuv en cong tac',
])
def test_transfer_title_without_hardcoded_name(title):
    result=classify_document(title)
    assert result.document_type==TRANSFER and result.classification_status=='CONFIRMED'
    assert result.confidence_is_probability is False


@pytest.mark.parametrize('title',['CHÀO MỪNG NHÂN SỰ MỚI','Chào mừng nhân sự mới','CHAO MUNG\nNHAN SU MOI'])
def test_welcome_title(title):
    assert classify_document(title).document_type==NEW_EMPLOYEE


@pytest.mark.parametrize('text',['QUYẾT ĐỊNH','Về việc bổ nhiệm công tác','Ảnh không có thông tin',''])
def test_unknown_is_not_assumed_transfer(text):
    result=classify_document(text)
    assert result.document_type==UNKNOWN and result.classification_status=='REVIEW'
    assert result.extractor is None


def test_conflicting_anchors_require_manual_choice():
    result=classify_document('CHÀO MỪNG NHÂN SỰ MỚI\nVề việc điều chuyển công tác')
    assert result.document_type==UNKNOWN and len(result.possible_types)==2


def test_article_one_can_corroborate_unreadable_title_without_extracting_fields():
    assert classify_document('QUYẾT ĐỊNH\nĐiều 1. Điều chuyển công tác đối với ông A.\nĐiều 2. Thi hành.').document_type==TRANSFER


def test_article_two_quote_cannot_change_type():
    result=classify_document('Về việc điều chuyển công tác\nĐiều 1. Điều chuyển.\nĐiều 2. CHÀO MỪNG NHÂN SỰ MỚI')
    assert result.document_type==TRANSFER


def test_title_text_is_not_discarded_when_geometry_places_it_below_top_roi():
    source='ANH: Nhân Sự Kiểm Thử\nCHÀO MỪNG NHÂN SỰ MỚI\nChức vụ: Kỹ sư\nNgày gia nhập: 20/11/2026'
    boxes=[{'text':'ANH:','top':100},{'text':'Nhân Sự Kiểm Thử','top':120},
           {'text':'CHÀO MỪNG NHÂN SỰ MỚI','top':600}]
    result=classify_document(source,ocr_words=boxes,image_height=1000)
    assert result.document_type==NEW_EMPLOYEE and result.classification_status=='CONFIRMED'


def test_geometry_cannot_hide_a_conflicting_title_in_whole_text():
    source='CHÀO MỪNG NHÂN SỰ MỚI\nVề việc điều chuyển công tác'
    boxes=[{'text':'CHÀO MỪNG NHÂN SỰ MỚI','top':100},{'text':'Về việc điều chuyển công tác','top':600}]
    assert classify_document(source,ocr_words=boxes,image_height=1000).document_type==UNKNOWN


def test_supporting_employee_labels_without_welcome_title_do_not_confirm_type():
    assert classify_document('ANH: Nhân Sự Kiểm Thử\nChức vụ: Kỹ sư\nNgày gia nhập: 20/11/2026').document_type==UNKNOWN


def test_decomposed_unicode_welcome_title():
    import unicodedata
    assert classify_document(unicodedata.normalize('NFD','CHÀO MỪNG NHÂN SỰ MỚI')).document_type==NEW_EMPLOYEE
