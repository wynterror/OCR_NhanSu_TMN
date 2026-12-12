"""Conservative, source-bounded extraction of six Article 1 fields."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re
import unicodedata

FIELDS = ('ho_ten', 'chuc_vu', 'so_dien_thoai', 'cong_trinh_hien_tai',
          'cong_trinh_dieu_chuyen', 'ngay_dieu_chuyen')
ARTICLE_HEADING = re.compile(r'(?<!\w)(?:Điều|Dieu)\s*([123Il])\s*[.．:、-]', re.IGNORECASE)
PHONE_LABEL = r'(?<!\w)(?:s\s*d\s*t|so\s+dien\s+thoai|dien\s+thoai|phone|tel)(?!\w)'
DATE_MARKER = r'(?:ke\s+tu\s+ngay|co\s+hieu\s+luc\s+tu\s+ngay|bat\s+dau\s+tu\s+ngay|tu\s+ngay)'
TRANSFER = (r'\b(?:nay\s+den\s+lam|nay\s+dieu\s+chuyen(?:\s+den(?:\s+lam)?)?|'
            r'duoc\s+dieu\s+chuyen(?:\s+den(?:\s+lam)?)?|dieu\s+chuyen\s+den(?:\s+lam)?|'
            r'chuyen\s+den\s+cong\s+tac|nay\s+den\s+cong\s+tac)\b')
EMAIL_ADDRESS = re.compile(
    r'(?:\bE[ \t-]*mail[ \t]*[:：]?[ \t]*)?[A-Z0-9._%+\-]+[ \t]*@[ \t]*[A-Z0-9.\-]+\.[A-Z]{2,}',
    re.IGNORECASE,
)
FOOTER = re.compile(
    r'(?im)^[ \t]*(?:noi\s+nhan\s*:|(?:tl|kt|tm)\s*\.|'
    r'(?:(?:pho|tong)\s+)*giam\s+doc\s*$|chu\s+tich\b|cong\s+ty\b|dia\s+chi\s*:)',
)


def _fold(value: str) -> str:
    value = unicodedata.normalize('NFD', value.casefold())
    return ''.join(c for c in value if unicodedata.category(c) != 'Mn').replace('đ', 'd')


def compact(text: str) -> str:
    return re.sub(r'\s+', ' ', text or '').strip()


def redact_email(text: str, *, preserve_offsets: bool = False) -> str:
    """Exclude contact email from business OCR surfaces, retaining the original image."""
    cleaned = EMAIL_ADDRESS.sub(lambda match: ' ' * len(match.group()), text or '')
    if preserve_offsets:
        return cleaned
    return '\n'.join(line.rstrip() for line in cleaned.splitlines() if line.strip()).strip()


@dataclass
class ParseOutput:
    article1_text: str
    fields: dict[str, str | None]
    warnings: list[str]
    status: str


def _article_region(ocr_text: str) -> tuple[str, list[str], int]:
    # NFC avoids using indices of an accent-folded NFD string on another string.
    text = unicodedata.normalize('NFC', ocr_text or '').replace('\r\n', '\n')
    if not text.strip():
        return '', ['OCR không nhận được văn bản.'], 0
    headings = []
    for match in ARTICLE_HEADING.finditer(text):
        prefix = text[:match.start()].rstrip()
        line_prefix = text[text.rfind('\n', 0, match.start()) + 1:match.start()]
        if line_prefix.strip() and prefix and prefix[-1] not in '.:;!?':
            continue  # A prose reference such as "theo Điều 1." is not a heading.
        digit = match.group(1)
        headings.append((1 if digit.lower() in ('i', 'l') else int(digit), match.start()))
    start = next((heading for heading in headings if heading[0] == 1), None)
    if not start:
        return '', ['Không tìm thấy tiêu đề Điều 1 trong ảnh.'], 0
    later = next((heading for heading in headings if heading[0] in (2, 3) and heading[1] > start[1]), None)
    warnings = []
    end = later[1] if later else len(text)
    if not later or later[0] == 3:
        warnings.append('Không thấy Điều 2 trong ảnh; cần kiểm tra ranh giới Điều 1.')
    if not later:
        footer = FOOTER.search(_fold(text), start[1])
        if footer:
            end = footer.start()
            warnings.append('Đã loại phần chữ ký/footer; ranh giới Điều 1 cần kiểm tra.')
    return text[start[1]:end].strip(), warnings, start[1]


def isolate_article_1(ocr_text: str) -> tuple[str, list[str]]:
    article, warnings, _ = _article_region(ocr_text)
    return compact(redact_email(article)), warnings


def _match_folded(pattern: str, text: str) -> str:
    text = unicodedata.normalize('NFC', text)
    match = re.search(pattern, _fold(text), re.IGNORECASE | re.DOTALL)
    return compact(text[match.start(1):match.end(1)]).strip(' ,.;:-') if match else ''


def _valid_phone(value: str) -> bool:
    # Common Vietnamese mobile/landline shapes; do not pad, repair or invent digits.
    return bool(re.fullmatch(r'(?:0|\+84)(?:[35789]\d{8}|2\d{9})', value))


def _phone(article: str, offset: int, warnings: list[str], ocr_words: list[dict]) -> str | None:
    labels = list(re.finditer(PHONE_LABEL + r'[ \t]*[:：.\-]?\s*', _fold(article)))
    values = []
    for index, label in enumerate(labels):
        tail_end = labels[index + 1].start() if index + 1 < len(labels) else len(article)
        tail = article[label.end():tail_end].split('\n', 1)[0]
        match = re.match(r'(?:\+[ \t]*)?[0-9OoIlSB(][0-9OoIlSB \t.\-()]*', tail)
        candidate = match.group().rstrip(' .-\t') if match else ''
        value = re.sub(r'[ \t.\-()]', '', candidate)
        if not _valid_phone(value):
            warnings.append('SĐT có nhãn nhưng thiếu chữ số, sai định dạng hoặc OCR chưa chắc chắn; cần kiểm tra.')
            continue
        if match and match.end() < len(tail) and tail[match.end()].isalnum() and not match.group().endswith((' ', '\t')):
            warnings.append('SĐT dính ký tự chưa xác định; cần kiểm tra.')
            continue
        values.append(value)
        begin = offset + label.end()
        end = begin + len(candidate)
        confidences = [word['confidence'] for word in ocr_words
                       if word['start'] < end and word['end'] > begin and word['confidence'] >= 0]
        # Conservative review threshold, not an estimated probability of correctness.
        if confidences and min(confidences) < 60:
            warnings.append('OCR chữ số SĐT có confidence thấp; cần đối chiếu ảnh gốc.')
    unique = set(values)
    if len(unique) > 1:
        warnings.append('Có nhiều SĐT khác nhau trong Điều 1; cần chọn thủ công.')
        return None
    return next(iter(unique)) if unique else None


TRANSFER_EXTRA_FIELDS = ('chuc_vu_cu', 'email')
EMAIL_LINE_LABEL = re.compile(r'(?im)^[ \t]*e[ \t-]*mail[ \t]*[:：][ \t]*(\S*)')
EMAIL_VALUE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}')


def _article_email(article: str, warnings: list[str]) -> str | None:
    """Email printed in Article 1 ("Email: …"), as read; never rewritten."""
    values = {match[1].rstrip('.,;:') for match in EMAIL_LINE_LABEL.finditer(article)}
    if not values:
        return None
    if len(values) != 1 or not EMAIL_VALUE.fullmatch(next(iter(values))):
        warnings.append('Email có nhãn nhưng OCR chưa đọc đúng định dạng; cần nhập theo ảnh gốc.')
        return None
    return values.pop()


AT_WORD = re.compile(r'\btai\b')
AT_SPELLINGS = {'tại', 'tai'}  # "tai" = OCR lost the mark; never tài/tái/tải/tại-less words


def _after_last_la(before: str) -> str | None:
    folded = _fold(unicodedata.normalize('NFC', before))
    match = None
    for match in re.finditer(r'[,;]\s*la\s+', folded):
        pass
    return unicodedata.normalize('NFC', before)[match.end():] if match else None


def _role_at(segment: str) -> tuple[str | None, str | None]:
    """Split "<role> tại [công trình|dự án] <place>" at the first real "tại"."""
    text = unicodedata.normalize('NFC', segment)
    for match in AT_WORD.finditer(_fold(text)):
        if text[match.start():match.end()].casefold() not in AT_SPELLINGS:
            continue
        role = compact(text[:match.start()]).strip(' ,.;:-')
        place = text[match.end():]
        prefix = re.match(r'\s*(?:cong\s+trinh|du\s+an)\s+', _fold(place))
        place = compact(place[prefix.end():] if prefix else place).strip(' ,.;:-')
        return role or None, place or None
    return None, None


def extract_article_1(ocr_text: str, *, ocr_words: list[dict] | None = None) -> ParseOutput:
    article, warnings, offset = _article_region(ocr_text)
    fields = dict.fromkeys(FIELDS)
    extra = dict.fromkeys(TRANSFER_EXTRA_FIELDS)
    if not article:
        return ParseOutput('', {**fields, **extra}, warnings, 'REVIEW')
    source = redact_email(article, preserve_offsets=True)
    fields['ho_ten'] = _match_folded(
        r'doi\s+voi\s+(?:(?:ong|ba|dong\s+chi)\s+)?(.+?)\s*[,;]\s*sinh\s+ngay\b', source,
    ) or _match_folded(r'doi\s+voi\s+(?:(?:ong|ba|dong\s+chi)\s+)?(.+?)\s*[,;]', source)
    marker = re.search(TRANSFER, _fold(source))
    if marker:
        before = source[:marker.start()]
        moved = unicodedata.normalize('NFC', source[marker.end():])
        fields['cong_trinh_hien_tai'] = _match_folded(
            r'\btai\s+(?:cong\s+trinh|du\s+an)\s+(.+?)\s*[,;]?\s*$', before,
        )
        current = _after_last_la(before)
        if current is not None:
            role, place = _role_at(current)
            extra['chuc_vu_cu'] = role
            fields['cong_trinh_hien_tai'] = fields['cong_trinh_hien_tai'] or place
        # Destination "<role> tại <place>": the place need not begin with
        # "công trình" (e.g. "Cụm công trình …"); a leading "công trình"/"dự án"
        # is dropped as before so earlier outputs keep their shape.
        end = re.search(r'\s+(?:' + DATE_MARKER + '|' + PHONE_LABEL + r')', _fold(moved))
        fields['chuc_vu'], fields['cong_trinh_dieu_chuyen'] = _role_at(moved[:end.start()] if end else moved)
        date_value = _match_folded(
            DATE_MARKER + r'\s*(\d{1,2}\s*[/-]\s*\d(?:[ \t]*\d)?\s*[/-]\s*\d{4})', moved,
        )
        if date_value:
            try:
                day, month, year = [int(value) for value in re.split(r'[/-]', re.sub(r'\s+', '', date_value))]
                fields['ngay_dieu_chuyen'] = date(year, month, day).isoformat()
            except ValueError:
                warnings.append('Ngày điều chuyển không hợp lệ; cần kiểm tra.')
    fields['so_dien_thoai'] = _phone(source, offset, warnings, ocr_words or [])
    extra['email'] = _article_email(article, warnings)
    for key in ('cong_trinh_hien_tai', 'cong_trinh_dieu_chuyen'):
        if fields[key]:
            fields[key] = fields[key].replace('—', '–')
    for key, display in (
        ('ho_ten', 'họ tên'), ('chuc_vu', 'chức vụ'),
        ('cong_trinh_hien_tai', 'công trình hiện tại'),
        ('cong_trinh_dieu_chuyen', 'công trình điều chuyển'),
        ('ngay_dieu_chuyen', 'ngày điều chuyển'),
    ):
        if not fields[key]:
            warnings.append(f'Chưa xác định được {display}; cần kiểm tra lại Điều 1.')
    fields = {key: value or None for key, value in fields.items()}
    # Optional extras never change SUCCESS/REVIEW: a missing email is valid data.
    return ParseOutput(redact_email(article), {**fields, **extra}, list(dict.fromkeys(warnings)), 'REVIEW' if warnings else 'SUCCESS')
