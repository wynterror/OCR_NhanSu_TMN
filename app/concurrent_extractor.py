"""Kiêm nhiệm (concurrent assignment) decisions: fields from Article 1 only.

Template observed on the five reviewed samples (2026-12-10):
  "Điều 1. Ông <name>, sinh ngày <dob>, là <current role> tại công trình
   <current project(s)>, nay kiêm <concurrent role> tại công trình
   <concurrent project> kể từ ngày <dd/mm/yyyy>."  then "SĐT: …".
The current role is kept separate from the concurrent role; neither replaces
the other. Values are slices of the OCR text: nothing is normalised, guessed
or completed. Every record stays REVIEW until a reviewer saves it, because
project names lost Vietnamese marks on 4/5 samples.
"""
from datetime import date
import re
import unicodedata

from app.appointment_extractor import clean_source
from app.parser import DATE_MARKER, ParseOutput, _article_region, _fold, _phone, compact

FIELDS = ('ho_ten', 'chuc_vu', 'cong_trinh_hien_tai', 'chuc_vu_kiem_nhiem',
          'cong_trinh_kiem_nhiem', 'ngay_hieu_luc', 'so_dien_thoai', 'email')
REQUIRED = ('ho_ten', 'chuc_vu', 'chuc_vu_kiem_nhiem', 'cong_trinh_kiem_nhiem', 'ngay_hieu_luc')
VERSION = 'concurrent-article1-v2'
EMAIL_LABEL = re.compile(r'(?im)^[ \t]*e[ \t-]*mail[ \t]*[:：][ \t]*(\S*)')
# Pragmatic syntax check of an OCR-read address; the value is never rewritten.
EMAIL_SHAPE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}')
TITLE_WITHOUT_CLAUSE = 'Tiêu đề là Kiêm nhiệm nhưng Điều 1 chưa đọc thấy "nay kiêm"; cần kiểm tra loại tài liệu.'
REVIEW_WARNING = 'Quyết định Kiêm nhiệm cần người duyệt đối chiếu ảnh gốc rồi Lưu trước khi xuất Excel.'
LABELS = {'ho_ten': 'họ tên', 'chuc_vu': 'chức vụ hiện tại', 'cong_trinh_hien_tai': 'công trình hiện tại',
          'chuc_vu_kiem_nhiem': 'chức vụ kiêm nhiệm', 'cong_trinh_kiem_nhiem': 'công trình kiêm nhiệm',
          'ngay_hieu_luc': 'ngày hiệu lực'}
CLAUSE = re.compile(
    r'dieu\s*[1il]\s*[.．:、-]\s*(?:ong|ba|dong\s+chi)\s+(?P<name>[^,\n]{2,80}?)\s*,'
    r'(?:\s*sinh\s+ngay\s+[0-9oil/.\-\s]{6,14}\s*,)?'
    r'\s*la\s+(?P<role>.{2,250}?)\s+tai\s+(?:cac\s+)?(?:cong\s+trinh\s+)?(?P<current>.{2,1500}?)\s*,?\s*'
    r'nay\s+kiem(?:\s+nhiem)?\s+(?P<concurrent_role>.{2,250}?)\s+tai\s+(?:cong\s+trinh\s+)?'
    r'(?P<concurrent>.{2,1500}?)\s*,?\s+' + DATE_MARKER +
    # OCR may split a two-digit day/month ("1 1"); digits are kept, only the gap is dropped.
    r'\s*(?P<day>\d(?:[ \t]?\d)?)\s*[/.-]\s*(?P<month>\d(?:[ \t]?\d)?)\s*[/.-]\s*(?P<year>\d{4})\b',
    re.DOTALL)


def _slice(source, match, group):
    # _fold keeps NFC string length, so folded spans index the NFC source.
    return compact(source[match.start(group):match.end(group)]).strip(' ,.;:') or None


def _email(article, warnings):
    labels = list(EMAIL_LABEL.finditer(article))
    if not labels:
        return None  # Not every decision lists an email; absence is not an error.
    values = {match[1].rstrip('.,;:') for match in labels}
    if len(values) != 1 or not EMAIL_SHAPE.fullmatch(next(iter(values))):
        warnings.append('Email có nhãn nhưng OCR chưa đọc đúng định dạng; cần nhập theo ảnh gốc.')
        return None
    return values.pop()


def _key(value):
    return re.sub(r'[^a-z0-9]+', '', _fold(value or ''))


def _repeated_spelling(source, offset, article, value):
    """Same project (folded) written differently after Article 1, or None.

    Measured on 5 samples: the repeat was right once and wrong once where
    Article 1 differed, so it is shown to the reviewer, never copied.
    """
    target = _key(value)
    if not target:
        return None
    tokens = re.findall(r'\S+', source[offset + len(article):])
    for start in range(len(tokens)):
        joined = ''
        for end in range(start, min(len(tokens), start + 30)):
            joined += _key(tokens[end])
            if joined == target:
                spelling = ' '.join(tokens[start:end + 1]).strip(' ,.;:')
                same = re.sub(r'\s*[-–—]\s*', '-', spelling) == re.sub(r'\s*[-–—]\s*', '-', value)
                return None if same else spelling
            if not target.startswith(joined):
                break
    return None


def extract_concurrent(ocr_text, *, words=(), title_only=False):
    source = unicodedata.normalize('NFC', ocr_text or '').replace('\r\n', '\n')
    article, warnings, offset = _article_region(source)
    fields = dict.fromkeys(FIELDS)
    if not article:
        return ParseOutput('', fields, [*warnings, REVIEW_WARNING], 'REVIEW')
    body = _fold(article)
    matches = list(CLAUSE.finditer(body))
    if len(matches) != 1:
        warnings.append('Điều 1 chưa khớp mẫu "là … tại …, nay kiêm … tại … kể từ ngày …"; cần nhập theo ảnh gốc.'
                        if not matches else 'Điều 1 có nhiều mệnh đề kiêm nhiệm; cần kiểm tra từng hồ sơ.')
    else:
        match = matches[0]
        for key, group in (('ho_ten', 'name'), ('chuc_vu', 'role'), ('cong_trinh_hien_tai', 'current'),
                           ('chuc_vu_kiem_nhiem', 'concurrent_role'), ('cong_trinh_kiem_nhiem', 'concurrent')):
            fields[key] = _slice(article, match, group)
        if fields['ho_ten'] and (re.search(r'\d', fields['ho_ten']) or len(fields['ho_ten'].split()) > 6):
            fields['ho_ten'] = None
        try:
            digits = lambda value: int(re.sub(r'\s', '', value))
            fields['ngay_hieu_luc'] = date(int(match['year']), digits(match['month']), digits(match['day'])).isoformat()
        except ValueError:
            warnings.append('Ngày hiệu lực trong Điều 1 không phải ngày hợp lệ; cần đối chiếu ảnh gốc.')
    for key in ('chuc_vu', 'chuc_vu_kiem_nhiem', 'ho_ten'):
        if len(fields[key] or '') > 250:
            fields[key] = None
            warnings.append('Trường tên hoặc chức vụ vượt giới hạn; cần đối chiếu Điều 1.')
    fields['so_dien_thoai'] = _phone(article, offset, warnings, list(words or ()))
    fields['email'] = _email(article, warnings)
    for key, label in (('cong_trinh_hien_tai', 'Công trình hiện tại'), ('cong_trinh_kiem_nhiem', 'Công trình kiêm nhiệm')):
        other = _repeated_spelling(source, offset, article, fields[key])
        if other:
            warnings.append(f'{label} được viết khác ở phần sau văn bản: "{other}"; cần đối chiếu dấu với ảnh gốc.')
    if title_only:
        warnings.append(TITLE_WITHOUT_CLAUSE)
    warnings.extend(f'Chưa đọc chắc {LABELS[key]}; cần đối chiếu ảnh gốc.' for key in REQUIRED if not fields[key])
    warnings.append(REVIEW_WARNING)
    return ParseOutput(clean_source(article), fields, warnings, 'REVIEW')
