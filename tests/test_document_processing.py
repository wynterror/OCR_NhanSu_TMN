from types import SimpleNamespace
from app import document_processing as pipeline
from app.parser import extract_article_1


TRANSFER='QUYẾT ĐỊNH\nVề việc điều chuyển công tác\nĐiều 1. Điều chuyển công tác đối với ông Nguyễn Văn Kiểm Thử, là Kỹ sư tại công trình A, nay đến làm Chỉ huy trưởng tại công trình B kể từ ngày 20/11/2026.\nĐiều 2. Thi hành.'


def result(text):
    return SimpleNamespace(text=text,confidence=90,words=[],language='vie+eng',psm=3,seconds=.1)


def test_transfer_keeps_existing_six_fields_exactly_and_does_not_call_other_extractor(monkeypatch):
    def forbidden(*args,**kwargs):raise AssertionError('Wrong extractor called')
    monkeypatch.setattr(pipeline,'extract_new_employee',forbidden)
    processed=pipeline.process_ocr_result(result(TRANSFER))
    assert processed.fields==extract_article_1(TRANSFER).fields
    assert processed.article1_text==extract_article_1(TRANSFER).article1_text
    assert processed.metrics['ocr_passes']==1 and processed.metrics['ocr_ms']==100


def test_unknown_never_runs_either_extractor_or_persists_unneeded_text(monkeypatch):
    def forbidden(*args,**kwargs):raise AssertionError('Unknown must await confirmation')
    monkeypatch.setattr(pipeline,'extract_new_employee',forbidden)
    monkeypatch.setattr(pipeline,'extract_article_1',forbidden)
    processed=pipeline.process_ocr_result(result('Ngày sinh 01/01/1990. Không xác định tài liệu.'))
    assert processed.fields=={} and processed.status=='REVIEW' and processed.raw_text==''


def test_welcome_only_runs_employee_extractor_and_keeps_birth_date_apart(monkeypatch):
    monkeypatch.setattr(pipeline,'extract_article_1',lambda *a,**k: (_ for _ in ()).throw(AssertionError('Transfer forbidden')))
    processed=pipeline.process_ocr_result(result('CHÀO MỪNG NHÂN SỰ MỚI\nANH: NGUYỄN VĂN KIỂM THỬ\nCHỨC VỤ: KỸ SƯ\nNgày gia nhập: 20/11/2026\nNgày sinh: 01/01/1990'))
    # v0.6.6: the poster biography is extracted too, each date in its own field.
    assert set(processed.fields)=={'ho_ten','chuc_vu','ngay_gia_nhap','ngay_sinh','chuyen_nganh','kinh_nghiem',
                                   'cong_trinh_hien_tai','ngay_bat_dau_cong_tac','so_dien_thoai'}
    assert processed.fields['ngay_gia_nhap']=='2026-11-20' and processed.fields['ngay_sinh']=='1990-01-01'


def test_manual_confirmation_is_not_a_fabricated_confidence_probability():
    processed=pipeline.process_ocr_result(result(TRANSFER),manual_type='TRANSFER_DECISION')
    assert processed.classification.method=='manual' and processed.classification.confidence is None
