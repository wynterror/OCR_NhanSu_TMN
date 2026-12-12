"""Extract only name, position, joining date from labelled welcome-poster text."""
from dataclasses import dataclass
from datetime import date
import re
import unicodedata

from app.document_classifier import fold

FIELDS = ('ho_ten', 'chuc_vu', 'ngay_gia_nhap')
VERSION = 'welcome-labels-v1'
NAME = re.compile(r'^(?:anh\s*[:：]|chi\s*[:：]|ho\s+ten\s*[:：]?)\s*', re.I)
POSITION = re.compile(r'^chuc\s+vu\s*[:：]?\s*', re.I)
JOIN = re.compile(r'\bngay\s+gia\s+nhap\b', re.I)
OTHER = re.compile(r'^(?:ngay sinh|sinh ngay|chuyen nganh|kinh nghiem|cong trinh|cong ty|chao mung|du an|so dien thoai|sdt|dien thoai|email|ngay tao)\b')
DATE = re.compile(r'(?<!\d)(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4})(?!\d)|(?<!\d)(\d{1,2})\s+thang\s+(\d{1,2})\s+nam\s+(\d{4})(?!\d)')
OTHER_DATE_CONTEXT = re.compile(r'\b(?:ngay sinh|sinh ngay|ngay tao|cong tac|bat dau lam viec|nhan viec tai|cong trinh|du an|kinh nghiem)\b')
ACRONYMS = {'QA', 'QC', 'QS', 'BIM', 'MEP', 'IT', 'HR', 'HSE', 'HSSE', 'PM', 'HCNS'}


def accent_fold(text):
    # Preserve punctuation and indices: NFC -> one character per Vietnamese base.
    return ''.join(c for c in unicodedata.normalize('NFD', text.casefold()) if unicodedata.category(c) != 'Mn').replace('đ', 'd')


@dataclass
class EmployeeOutput:
    fields: dict
    warnings: list[str]
    status: str
    source_text: str


def _display_name(value):
    return value.title() if value.isupper() else value


def _display_position(value):
    letters=[c for c in value if c.isalpha()]
    if value.isupper() or (letters and sum(c.isupper() for c in letters)/len(letters)>.8):
        value = value.lower()
        value = value[:1].upper() + value[1:]
        value = re.sub(r'\b[a-z]+\b', lambda m: m.group().upper() if m.group().upper() in ACRONYMS else m.group(), value)
        value = re.sub(r'(?<= - )(\w)',lambda m:m.group().upper(),value)
    return value


def extract_new_employee(text, *, ocr_words=None):
    lines = [' '.join(unicodedata.normalize('NFC', line).split()) for line in (text or '').splitlines() if line.strip()]
    values = {key: [] for key in FIELDS}
    warnings = []
    for i, line in enumerate(lines):
        normalized = accent_fold(line)
        for key, pattern in (('ho_ten', NAME), ('chuc_vu', POSITION)):
            match = pattern.match(normalized)
            if not match:
                continue
            value = line[match.end():].strip(' :：;')
            # OCR may place neighbouring labels on one line. Never swallow them.
            stop = re.search(r'\b(?:chuc\s+vu|ngay\s+gia\s+nhap|ngay\s+sinh|sdt|so\s+dien\s+thoai)\s*[:：]', accent_fold(value))
            if stop:
                value = value[:stop.start()].rstrip(' ,;')
            candidates = [value] if value else []
            for following in lines[i+1:i+3]:
                folded = fold(following)
                if NAME.match(accent_fold(following)) or POSITION.match(accent_fold(following)) or JOIN.search(folded) or OTHER.match(folded):
                    break
                # At most one following name line; wrapped positions may span two.
                if key == 'ho_ten' and candidates:
                    break
                candidates.append(following)
            value = ' '.join(candidates).strip(' :：;,.')
            if value and not OTHER.match(fold(value)) and 'chao mung' not in fold(value) and 'cong ty' not in fold(value):
                values[key].append(value)
        joining = JOIN.search(normalized)
        if joining:
            segment = normalized[joining.end():]
            # A birthday or project date terminates the joining context.
            explicit = OTHER_DATE_CONTEXT.split(segment, maxsplit=1)
            segment = explicit[0]
            if len(explicit) == 1 and i + 1 < len(lines):
                continuation = accent_fold(lines[i+1])
                if DATE.fullmatch(continuation.strip(' .:;,')):
                    segment += ' ' + continuation
            for match in DATE.finditer(segment):
                d, m, y = match.groups()[:3] if match.group(1) else match.groups()[3:]
                try:
                    values['ngay_gia_nhap'].append(date(int(y), int(m), int(d)).isoformat())
                except ValueError:
                    warnings.append('Ngày gia nhập không hợp lệ; cần đối chiếu ảnh gốc.')
    fields = dict.fromkeys(FIELDS)
    for key in FIELDS:
        found = list(dict.fromkeys(values[key]))
        if len(found) == 1:
            fields[key] = found[0]
            if key != 'ngay_gia_nhap' and len(fields[key]) > 250:
                fields[key] = None
                warnings.append('Trường quá dài; cần đối chiếu ảnh và nhập lại.')
        else:
            warnings.append('Thiếu hoặc mâu thuẫn ' + {'ho_ten':'họ tên', 'chuc_vu':'chức vụ', 'ngay_gia_nhap':'ngày gia nhập'}[key] + '; cần kiểm tra.')
    if fields['ho_ten']:
        if len(fields['ho_ten'].split()) < 2 or not any(unicodedata.category(c) == 'Ll' or c.isalpha() for c in fields['ho_ten']):
            warnings.append('Họ tên chưa đủ bằng chứng; cần kiểm tra.')
        if fields['ho_ten'].isascii():
            warnings.append('Họ tên không có dấu; không tự khôi phục dấu tiếng Việt.')
        fields['ho_ten'] = _display_name(fields['ho_ten'])
    if fields['chuc_vu']:
        fields['chuc_vu'] = _display_position(fields['chuc_vu'])
    if ocr_words:
        relevant = [w for w in ocr_words if w.get('text') and w.get('confidence', -1) >= 0]
        if relevant and sum(w['confidence'] for w in relevant) / len(relevant) < 65:
            warnings.append('OCR confidence thấp; cần kiểm tra các trường trước khi xác nhận.')
        # A strong title must not hide a weak token inside a business field.
        business_tokens = set(fold(' '.join(str(v or '') for v in fields.values())).split())
        if any(w['confidence'] < 75 and fold(w['text']) in business_tokens for w in relevant):
            warnings.append('Có ký tự OCR confidence thấp trong trường nhân sự; cần đối chiếu ảnh gốc.')
    # Only necessary source fields are retained. Original image remains available;
    # birthday, phone, portrait, experience etc are not copied into OCR JSON/text.
    source = '\n'.join(label + ': ' + str(fields[key] or '') for key, label in (
        ('ho_ten','Họ tên'), ('chuc_vu','Chức vụ'), ('ngay_gia_nhap','Ngày gia nhập')))
    return EmployeeOutput(fields, warnings, 'REVIEW' if warnings or not all(fields.values()) else 'SUCCESS', source)
