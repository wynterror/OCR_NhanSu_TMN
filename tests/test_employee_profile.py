"""Welcome-poster biography fields (v0.6.6). Synthetic text only: no real people or sites."""
import unicodedata
from types import SimpleNamespace

from PIL import Image

from app.document_processing import process_ocr_result
from app.employee_profile import extract_profile, extract_profile_text, parse_phone


def lines(*rows, gap=40, height=30):
    out = []
    for index, row in enumerate(rows):
        out.append([{'text': word, 'left': 10 + j * 50, 'top': 100 + index * gap, 'width': 45, 'height': height}
                    for j, word in enumerate(row.split())])
    return out


POSTER = (
    '> Ngày sinh: 03 tháng 04 năm 1990',
    '> Chuyên ngành: Kỹ thuật Cầu đường',
    '> Kinh nghiệm Thi công: 7 năm',
    '> Ngày gia nhập Công ty: 05/11/2026',
    '> Công tác tại: Dự án Thử nghiệm - 2026',
    '> Thông tin liên hệ: 0912 345 678',
)


def test_labelled_fields_and_multiple_dates_stay_apart():
    fields, review, warnings, _ = extract_profile_text('\n'.join(POSTER))
    assert fields == {'ngay_sinh': '1990-04-03', 'chuyen_nganh': 'Kỹ thuật Cầu đường', 'kinh_nghiem': '7 năm',
                      'cong_trinh_hien_tai': 'Dự án Thử nghiệm - 2026', 'ngay_bat_dau_cong_tac': None,
                      'so_dien_thoai': '0912345678'}
    assert not any(review.values()) and warnings == []


def test_tu_ngay_after_place_is_work_start_not_joining_date():
    text = '- Sinh ngày: 01/02/1985 |\n- Công tác tại: Dự án Thử nghiệm - 2026 |\ntừ ngày 23/11/2026\n- Thông tin liên hệ: 0987 654 321'
    fields, review, _, _ = extract_profile_text(text)
    assert fields['ngay_sinh'] == '1985-02-01'
    assert fields['ngay_bat_dau_cong_tac'] == '2026-11-23'
    assert fields['cong_trinh_hien_tai'] == 'Dự án Thử nghiệm - 2026'
    assert fields['chuyen_nganh'] is None and fields['kinh_nghiem'] is None
    general = SimpleNamespace(text='CHÀO MỪNG NHÂN SỰ MỚI\nAnh: Người Thử Nghiệm\nChức vụ: Kỹ sư\n' + text,
                              words=[], scale=1, confidence=85, seconds=0, language='vie+eng')
    result = process_ocr_result(general, image=None, image_height=0)
    assert result.classification.document_type == 'NEW_EMPLOYEE'
    assert result.fields['ngay_gia_nhap'] is None  # "từ ngày" is not evidence of joining the company
    assert result.fields['ngay_bat_dau_cong_tac'] == '2026-11-23'
    assert result.status == 'REVIEW'


def test_inline_tu_ngay_is_split_from_place():
    fields, _, _, _ = extract_profile_text('Công tác tại: Dự án Thử nghiệm từ ngày 19/10/2026')
    assert fields['cong_trinh_hien_tai'] == 'Dự án Thử nghiệm'
    assert fields['ngay_bat_dau_cong_tac'] == '2026-10-19'


def test_wrapped_place_joins_close_continuation_only():
    rows = lines('> Công tác tại: Khu đô thị thử nghiệm phía', 'Bắc mở rộng', '> Thông tin liên hệ: 0912 345 678')
    fields, _, _, _ = extract_profile(rows)
    assert fields['cong_trinh_hien_tai'] == 'Khu đô thị thử nghiệm phía Bắc mở rộng'
    far = lines('> Công tác tại: Dự án Thử nghiệm', gap=40) + lines('Cùng chào đón thành viên mới', gap=40)
    for word in far[1]:
        word['top'] += 400
    assert extract_profile(far)[0]['cong_trinh_hien_tai'] == 'Dự án Thử nghiệm'


def test_nfd_input_and_misread_label_initial():
    nfd = unicodedata.normalize('NFD', '> 0ông tác tại: Dự án Thử nghiệm\n> Chuyên ngành: Điện tự động hóa')
    fields, _, _, _ = extract_profile_text(nfd)
    assert fields['cong_trinh_hien_tai'] == 'Dự án Thử nghiệm'
    assert fields['chuyen_nganh'] == 'Điện tự động hóa'
    assert unicodedata.is_normalized('NFC', fields['chuyen_nganh'])


def test_phone_kept_as_text_with_leading_zero_and_invalid_phone_reviewed():
    assert parse_phone('0912 345 678') == '0912345678'
    assert parse_phone('0912.345.678') == '0912345678'
    assert parse_phone('+84 912 345 678') == '+84912345678'
    fields, review, warnings, _ = extract_profile_text('Thông tin liên hệ: 0912 34')
    assert fields['so_dien_thoai'] is None and review['so_dien_thoai'] and warnings


def test_invalid_or_implausible_dates_are_null_and_reviewed():
    fields, review, _, _ = extract_profile_text('Ngày sinh: 31/02/1990\nTừ ngày: 23/11/2026')
    assert fields['ngay_sinh'] is None and review['ngay_sinh']
    fields, review, _, _ = extract_profile_text('Ngày sinh: 20/11/2026')
    assert fields['ngay_sinh'] is None and review['ngay_sinh']


def test_repeated_label_is_conflict_not_guess():
    fields, review, _, _ = extract_profile_text('Chuyên ngành: Cơ khí\nChuyên ngành: Điện')
    assert fields['chuyen_nganh'] is None and review['chuyen_nganh']


def test_unlabelled_sentence_is_not_extracted():
    fields, _, _, _ = extract_profile_text('- Anh Thử đã có 14 năm kinh nghiệm trong lĩnh vực xây dựng')
    assert fields['kinh_nghiem'] is None


def reader(answers, calls):
    def read(box, lang, mode):
        calls.append((mode, lang))
        return answers[(mode, lang)]
    return read


def test_three_identical_pipelines_are_accepted():
    calls = []
    image = Image.new('RGB', (800, 400))
    fields, review, warnings, evidence = extract_profile(
        lines('> Chuyên ngành: Kỹ thuật Cầu đường'), image=image,
        read_line=reader({('gray', 'vie+eng'): '> Chuyên ngành: Kỹ thuật Cầu đường',
                          ('white', 'vie'): 'Kỹ thuật Cầu đường'}, calls))
    assert fields['chuyen_nganh'] == 'Kỹ thuật Cầu đường' and not review['chuyen_nganh'] and not warnings
    assert calls == [('gray', 'vie+eng'), ('white', 'vie')] and evidence['line_ocr_passes'] == 2


def test_page_and_gray_agreeing_on_a_lost_mark_is_not_accepted_without_the_third_read():
    """Page and grayscale line can lose the same tone mark; the white-stroke read must agree too."""
    image = Image.new('RGB', (800, 400))
    fields, review, warnings, _ = extract_profile(
        lines('> Công tác tại: Trung tâm hành chính Thành Phố Thử - 2026'), image=image,
        read_line=reader({('gray', 'vie+eng'): '> Công tác tại: Trung tâm hành chính Thành Phố Thử - 2026',
                          ('white', 'vie'): 'Trung tâm hành chính Thành Phố Thừ - 2026'}, []))
    assert review['cong_trinh_hien_tai'] and any('nơi công tác' in w for w in warnings)
    # A failed third read is not agreement either.
    def broken_white(box, lang, mode):
        if mode == 'white':
            raise TimeoutError('timeout')
        return '> Công tác tại: Dự án Thử nghiệm'
    _, review, _, _ = extract_profile(lines('> Công tác tại: Dự án Thử nghiệm'), image=image, read_line=broken_white)
    assert review['cong_trinh_hien_tai']


def test_disagreeing_reads_stay_in_review_even_when_line_reads_agree():
    calls = []
    image = Image.new('RGB', (800, 400))
    # Page read drops a mark; two line reads agree on a different (possibly wrong) mark.
    fields, review, warnings, evidence = extract_profile(
        lines('> Kinh nghiệm Thi công: 10 năm'), image=image,
        read_line=reader({('gray', 'vie+eng'): '> Kinh nghiệm Thi công: 10 nắm',
                          ('white', 'vie'): '10 nắm'}, calls))
    assert review['kinh_nghiem'] and any('kinh nghiệm' in w for w in warnings)
    assert evidence['fields']['kinh_nghiem']['agreed'] is False
    assert len(calls) == 2


def test_best_guess_is_word_majority_and_still_review():
    image = Image.new('RGB', (800, 400))
    fields, review, _, _ = extract_profile(
        lines('> Chuyên ngành: Xay dựng dan dụng'), image=image,
        read_line=reader({('gray', 'vie+eng'): 'Chuyên ngành: Xây dựng dân dung',
                          ('white', 'vie'): 'Xây dưng dân dụng'}, []))
    assert fields['chuyen_nganh'] == 'Xây dựng dân dụng' and review['chuyen_nganh']


def test_line_read_failure_keeps_page_value_in_review_and_budget_is_bounded():
    calls = []
    def broken(box, lang, mode):
        calls.append(mode)
        raise TimeoutError('tesseract timeout')
    image = Image.new('RGB', (800, 400))
    rows = lines('> Chuyên ngành: Cơ khí', '> Kinh nghiệm: 3 năm', '> Công tác tại: Dự án Thử nghiệm')
    fields, review, _, evidence = extract_profile(rows, image=image, read_line=broken, budget_calls=4)
    assert fields['chuyen_nganh'] == 'Cơ khí' and review['chuyen_nganh']
    assert len(calls) <= 4 and evidence['line_ocr_passes'] <= 4


def test_stray_fragment_beside_block_is_skipped_and_wrapped_place_keeps_start_date():
    """A frame fragment right of the text column must not cut a wrapped place name."""
    rows = lines('- Công tác tại: Khu đô thị thử nghiệm phía', 'sinh thái Đồi Giả Lập từ ngày 01/12/2026',
                 '- Thông tin liên hệ: 0912 345 678')
    fragment = [{'text': 'BP', 'left': 900, 'top': 136, 'width': 30, 'height': 14}]
    fields, review, _, _ = extract_profile([rows[0], fragment, rows[1], rows[2]])
    assert fields['cong_trinh_hien_tai'] == 'Khu đô thị thử nghiệm phía sinh thái Đồi Giả Lập'
    assert fields['ngay_bat_dau_cong_tac'] == '2026-12-01'
    assert fields['so_dien_thoai'] == '0912345678'


def test_wrapped_line_reread_cuts_tu_ngay_like_the_page_read():
    image = Image.new('RGB', (900, 400))
    rows = lines('- Công tác tại: Khu thử nghiệm phía', 'Bắc mở rộng từ ngày 01/12/2026')
    answers = iter(['- Công tác tại: Khu thử nghiệm phía', 'Bắc mở rộng từ ngày 01/12/2026'] * 2)
    fields, review, _, _ = extract_profile(rows, image=image, read_line=lambda box, lang, mode: next(answers))
    assert fields['cong_trinh_hien_tai'] == 'Khu thử nghiệm phía Bắc mở rộng' and not review['cong_trinh_hien_tai']
    assert fields['ngay_bat_dau_cong_tac'] == '2026-12-01'
