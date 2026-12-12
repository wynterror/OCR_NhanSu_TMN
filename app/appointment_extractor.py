"""Appointment clauses from Article 1, with a signing date from the header."""
from datetime import date
import re
import unicodedata

from app.employee_grade import GRADE_CODES
from app.parser import (DATE_MARKER, PHONE_LABEL, ParseOutput, _article_region, _fold,
                        _match_folded, _phone, redact_email)

FIELDS = ('ho_ten', 'chuc_vu_cu', 'chuc_vu_moi', 'cap_bac',
          'ngay_ky', 'ngay_hieu_luc', 'so_dien_thoai')
# The signing date is optional since v0.5.8: it is kept when the printed header
# is read confidently, otherwise the workbook uses the effective date (export
# only, never written back). Handwritten values are never guessed.
REQUIRED = ('ho_ten', 'chuc_vu_moi', 'cap_bac', 'ngay_hieu_luc')
LEGACY_NUMBER_WARNING = 'Chưa đọc chắc số quyết định ở đầu trang; cần đối chiếu ảnh gốc.'
LEGACY_SIGNING_WARNING = 'Chưa đọc chắc ngày ký ở đầu trang; cần đối chiếu ảnh gốc.'
DATE_VALUE = (r'(\d{1,2})\s*(?:[/.-]\s*(\d{1,2})\s*[/.-]\s*|'
              r'thang\s*(\d{1,2})\s*nam\s*)(\d{4})\b')
SIGNING = re.compile(r'(?m)(?:,[ \t]*ngay|^[ \t]*ngay[ \t]+ky[ \t]*[:：])[ \t]*' + DATE_VALUE)
EFFECTIVE = re.compile(r'\b' + DATE_MARKER + r'\s*' + DATE_VALUE)
NAME = r'\bbo\s+nhiem\s+(?:(?:lai|co\s+thoi\s+han)\s+)?(?:ong|ba|dong\s+chi)\s+([^,;\n]+?(?:\n[^,;\n]+?)?)(?=\s*[,;]|\s+giu\b|\s+lam\b|$)'
ROLE_MARKER = r'\b(?:(?:nay|tiep\s+tuc)\s+(?:giu(?:\s+chuc\s+vu)?|dam\s+nhiem|lam)|giu\s+chuc\s+vu|bo\s+nhiem\s+giu\s+chuc\s+vu)\b'
GRADE = re.compile(r'(?m)^[ \t]*cap\s+bac[ \t]*[:：-]?[ \t]*(?:cap\s+)?([0-9][a-z]?)(?=[ \t]*[.;]?[ \t]*$)')
EMAIL_LINE = re.compile(r'(?im)^[ \t]*e[ \t-]*mail[ \t]*[:：].*$')
VERSION = 'appointment-article1-v2'


def clean_source(text):
    return redact_email(EMAIL_LINE.sub(lambda match: ' ' * len(match.group()), text))


def _date(match):
    if match is None:
        return None
    day, numeric_month, written_month, year = match.groups()
    try:
        return date(int(year), int(numeric_month or written_month), int(day)).isoformat()
    except ValueError:
        return None


def _uncertain_header(image, words, match, scale):
    # Some printed letterheads have handwritten values in blue ink. Exact-looking
    # digits from full-page OCR can still be wrong there. Inspect only the word
    # boxes belonging to the candidate value, keeping the original untouched.
    spans = [match.span(group) for group in range(1, len(match.groups()) + 1) if match[group] is not None]
    for word in words:
        if not any(word['start'] < end and word['end'] > start for start, end in spans):
            continue
        confidence = word.get('confidence')
        if confidence is not None and not 60 <= confidence <= 100:
            return True
        if image is None:
            continue
        left, top, width, height = (word.get(key, 0) for key in ('left', 'top', 'width', 'height'))
        if not width or not height:
            continue
        box = (left // scale, top // scale, (left + width + scale - 1) // scale,
               (top + height + scale - 1) // scale)
        with image.crop(box) as crop, crop.convert('RGB') as rgb:
            pixels = rgb.get_flattened_data() if hasattr(rgb, 'get_flattened_data') else rgb.getdata()
            ink = sum(blue - red >= 16 and blue - green >= 8 and red < 215 for red, green, blue in pixels)
            if ink >= max(5, rgb.width * rgb.height * .025):
                return True
    return False


# Locates the printed letterhead line ", ngày … tháng … năm YYYY" for review.
# The handwritten day/month may be unreadable; this never reads their values and
# never contributes to fields, warnings or status.
SIGNING_LINE = re.compile(r',[ \t]*ngay[^\n]{0,24}?thang[^\n]{0,24}?\bnam[ \t]*\d{4}\b')
SIGNING_REGION_VERSION = 'signing-line-v1'


def signing_region(ocr_text, words, *, scale=1, image_size=None):
    """Bounding box of the single header signing-date line, original pixels, or None."""
    source = unicodedata.normalize('NFC', ocr_text or '').replace('\r\n', '\n')
    article, _, offset = _article_region(source)
    if not article or not image_size:
        return None
    folded = _fold(source[:offset])
    heading = re.search(r'\b(?:quyet\s*dinh|ve\s+viec\s+bo\s+nhiem)\b', folded)
    if not heading:
        return None
    matches = list(SIGNING_LINE.finditer(folded[:heading.start()]))
    if len(matches) != 1:
        return None
    start, end = matches[0].span()
    taken = [w for w in words or () if all(k in w for k in ('start', 'end', 'left', 'top', 'width', 'height'))
             and w['start'] < end and w['end'] > start and w['width'] > 0 and w['height'] > 0]
    if len(taken) < 3:
        return None
    scale = scale or 1
    heights = sorted(w['height'] for w in taken)
    line = heights[len(heights) // 2]
    left = min(w['left'] for w in taken) - line * 3
    top = min(w['top'] for w in taken) - line * 1.2
    right = max(w['left'] + w['width'] for w in taken) + line * 1.5
    bottom = max(w['top'] + w['height'] for w in taken) + line * .8
    width, height = image_size
    box = [max(0, int(left / scale)), max(0, int(top / scale)),
           min(width, int(-(-right // scale))), min(height, int(-(-bottom // scale)))]
    # A letterhead line: upper part of the page, one text line tall.
    if not (box[0] < box[2] and box[1] < box[3] and box[3] - box[1] <= height * .15
            and box[1] <= height * .45):
        return None
    return {'bbox': box, 'method': 'header_date_line', 'version': SIGNING_REGION_VERSION,
            'image_size': [width, height]}


def extract_appointment(ocr_text, *, words=(), image=None, scale=1):
    source = unicodedata.normalize('NFC', ocr_text or '').replace('\r\n', '\n')
    article, warnings, offset = _article_region(source)
    fields = dict.fromkeys(FIELDS)
    if not article:
        return ParseOutput('', fields, warnings, 'REVIEW')

    # The signing date comes from the letterhead, separate from the effective date.
    folded_header = _fold(source[:offset])
    heading = re.search(r'\b(?:quyet\s*dinh|ve\s+viec\s+bo\s+nhiem)\b', folded_header)
    header = folded_header[:heading.start()] if heading else ''
    signing = list(SIGNING.finditer(header))
    if len(signing) == 1 and not _uncertain_header(image, words, signing[0], scale):
        fields['ngay_ky'] = _date(signing[0])

    article_source = EMAIL_LINE.sub(lambda match: ' ' * len(match.group()), article)
    body = _fold(article_source)
    clause = re.match(r'\s*dieu\s*[1il]\s*[.．:、-]\s*bo\s+nhiem\b', body)
    if not clause:
        warnings.append('Điều 1 chưa xác nhận được mệnh đề bổ nhiệm.')
        return ParseOutput(clean_source(article), fields, warnings, 'REVIEW')

    names = list(re.finditer(NAME, body))
    if len(names) > 1:
        warnings.append('Điều 1 có nhiều người được bổ nhiệm; cần kiểm tra từng hồ sơ.')
        return ParseOutput(clean_source(article), fields, warnings, 'REVIEW')
    fields['ho_ten'] = _match_folded(NAME, article_source) or None
    role = re.search(ROLE_MARKER, body)
    if role:
        previous = article_source[:role.start()]
        current = article_source[role.end():]
        fields['chuc_vu_cu'] = _match_folded(r'[,;]\s*(?:hien\s+la|dang\s+giu\s+chuc\s+vu|la)\s+(.+?)\s*[,;]?\s*$', previous) or None
        fields['chuc_vu_moi'] = _match_folded(
            r'^\s*(.+?)(?=\s+(?:(?:co\s+hieu\s+luc\s+)?' + DATE_MARKER + '|' + PHONE_LABEL +
            r'|cap\s+bac\b)|[.;](?:\s|$)|$)', current) or None
        dates = {_date(match) for match in EFFECTIVE.finditer(_fold(current))}
        if len(dates) == 1:
            fields['ngay_hieu_luc'] = dates.pop()
    grades = {match[1].upper() for match in GRADE.finditer(body)}
    if len(grades) == 1 and next(iter(grades)) in GRADE_CODES:
        fields['cap_bac'] = grades.pop()
    fields['so_dien_thoai'] = _phone(article_source, offset, warnings, words)
    for key in ('ho_ten', 'chuc_vu_cu', 'chuc_vu_moi'):
        if len(fields[key] or '') > 250:
            fields[key] = None
            warnings.append('Trường tên hoặc chức vụ vượt giới hạn; cần đối chiếu Điều 1.')
    labels = {'ho_ten': 'họ tên',
              'chuc_vu_moi': 'chức vụ mới', 'cap_bac': 'cấp bậc ghi trong Điều 1',
              'ngay_hieu_luc': 'ngày hiệu lực trong Điều 1'}
    warnings.extend(f'Chưa đọc chắc {labels[key]}; cần đối chiếu ảnh gốc.' for key in REQUIRED if not fields[key])
    if fields['ngay_ky'] and fields['ngay_hieu_luc'] and fields['ngay_hieu_luc'] < fields['ngay_ky']:
        warnings.append('Ngày hiệu lực trước ngày ký; cần đối chiếu cả hai ngày.')
    return ParseOutput(clean_source(article), fields, warnings, 'REVIEW' if warnings else 'SUCCESS')
