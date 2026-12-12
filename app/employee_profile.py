"""Welcome-poster biography fields, read by label (no fixed coordinates).

Fields: birth date, specialization, experience, place of work ("Công tác tại"),
a start date at that place ("từ ngày" right after it), and the contact phone.
The joining date stays with the existing extractor; "từ ngày" is never used as
the company joining date.

Values come from the full-page OCR lines. Text values are then re-read from
their own grayscale line crop (bounded). A value is accepted only when the
page read and both line reads are identical; otherwise a word-wise best guess is
kept and the field is flagged for review.
No dictionary, name list or sample-specific text is used.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date

from app.document_classifier import fold


def fold_keep(text):
    """Accent/case fold with one output char per NFC input char (offsets stay valid)."""
    out = []
    for char in unicodedata.normalize('NFC', text or ''):
        base = ''.join(c for c in unicodedata.normalize('NFD', char.casefold()) if unicodedata.category(c) != 'Mn')
        out.append((base.replace('đ', 'd') or char)[:1])
    return ''.join(out)

VERSION = 'employee-profile-v3'
FIELDS = ('ngay_sinh', 'chuyen_nganh', 'kinh_nghiem', 'cong_trinh_hien_tai', 'ngay_bat_dau_cong_tac', 'so_dien_thoai')
TEXT_FIELDS = ('chuyen_nganh', 'kinh_nghiem', 'cong_trinh_hien_tai')
LABELS = {
    'ngay_sinh': r'(?:ngay\s*sinh|sinh\s*ngay)',
    'chuyen_nganh': r'chuyen\s*nganh',
    'kinh_nghiem': r'kinh\s*nghiem[^:：]{0,30}?',
    'ngay_gia_nhap': r'ngay\s*gia\s*nhap[^:：]{0,40}?',
    # The first letter of "Công" is often misread (0/G/t); the rest of the label must match.
    'cong_trinh_hien_tai': r'(?:\w?ong\s*tac\s*tai|noi\s*cong\s*tac)',
    'so_dien_thoai': r'(?:thong\s*tin\s*lien\s*he|so\s*dien\s*thoai|dien\s*thoai|sdt)',
}
BULLET = re.compile(r'^[\s>»►▶•*\-–—|_.,:;"“”\'`~]+')
LABELLED = re.compile(r'^(' + '|'.join(f'(?P<{k}>{v})' for k, v in LABELS.items()) + r')\s*[:：]\s*', re.I)
START = re.compile(r'^tu\s*ngay\b\s*[:：]?\s*', re.I)
INLINE_START = re.compile(r'[\s,;(]+tu\s*ngay\b', re.I)
DATE = re.compile(r'(?<!\d)(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4})(?!\d)'
                  r'|(?<!\d)(\d{1,2})\s*thang\s*(\d{1,2})\s*nam\s*(\d{4})(?!\d)')
LABEL_NAMES = {'ngay_sinh': 'ngày sinh', 'chuyen_nganh': 'chuyên ngành', 'kinh_nghiem': 'kinh nghiệm',
               'cong_trinh_hien_tai': 'nơi công tác', 'ngay_bat_dau_cong_tac': 'ngày bắt đầu công tác',
               'so_dien_thoai': 'số điện thoại'}


def _nfc(text):
    return unicodedata.normalize('NFC', text or '')


def _strip_bullet(text):
    text = _nfc(text)
    return text[BULLET.match(text).end():] if BULLET.match(text) else text


def clean_value(text):
    """Trim OCR edge noise only (frame bars, quotes, stray symbols); keep inner text."""
    text = ' '.join(_nfc(text).split())
    text = re.sub(r'^[^\w(]+', '', text)
    return re.sub(r'[^\w)]+$', '', text)


def parse_date(text):
    match = DATE.search(fold_keep(text))
    if not match:
        return None, False
    d, m, y = match.groups()[:3] if match.group(1) else match.groups()[3:]
    try:
        return date(int(y), int(m), int(d)).isoformat(), True
    except ValueError:
        return None, True


def parse_phone(text):
    digits = re.sub(r'[\s.\-]', '', text or '')
    match = re.search(r'(?<!\d)(?:\+84|0)\d{9,10}(?!\d)', digits)
    if not match:
        return None
    value = match.group()
    # Vietnamese mobile/landline shapes only; never pad or invent digits.
    return value if re.fullmatch(r'(?:0|\+84)(?:[35789]\d{8}|2\d{9})', value) else None


def labelled(text):
    """(field, value) when a line starts with a known label followed by ':'."""
    body = _strip_bullet(text)
    match = LABELLED.match(fold_keep(body))
    if not match:
        return None, None
    field = next(k for k in LABELS if match.group(k))
    return field, body[match.end():]


def _line_box(line, size, pad=.3):
    h = max(w['height'] for w in line)
    return (max(0, int(min(w['left'] for w in line) - h * pad)), max(0, int(min(w['top'] for w in line) - h * .25)),
            min(size[0], int(max(w['left'] + w['width'] for w in line) + h * pad)),
            min(size[1], int(max(w['top'] + w['height'] for w in line) + h * .25)))


def _text(line):
    return ' '.join(w['text'] for w in line)


def _continuation(previous, line):
    gap = min(w['top'] for w in line) - max(w['top'] + w['height'] for w in previous)
    height = max(w['height'] for w in previous)
    return -height * .5 <= gap <= height * 1.2


def _aligned(anchor, line):
    """A wrapped value stays in the text column of its labelled line.

    Stray OCR fragments beside the block (frame edges, decorations) start to the
    right of the labelled line and do not overlap it horizontally."""
    left, right = min(w['left'] for w in anchor), max(w['left'] + w['width'] for w in anchor)
    start = min(w['left'] for w in line)
    end = max(w['left'] + w['width'] for w in line)
    height = max(w['height'] for w in anchor)
    return start >= left - 2 * height and start < right and min(end, right) - max(start, left) > 0


def _trim_trailing_noise(line):
    """Drop a trailing cluster that is separated by an unusual gap and looks like
    decoration read as text (frame edges, glow): it needs two of three signs —
    low confidence, abnormal height, no real word. Ordinary words are kept."""
    if len(line) < 3:
        return line
    words = sorted(line, key=lambda w: w['left'])
    heights = sorted(w['height'] for w in words)
    height = heights[len(heights) // 2]
    gaps = [b['left'] - (a['left'] + a['width']) for a, b in zip(words, words[1:])]
    gap = sorted(gaps)[len(gaps) // 2]
    for index, value in enumerate(gaps, 1):
        if value <= max(2.5 * max(gap, 1), height):
            continue
        tail = words[index:]
        confidences = [w['confidence'] for w in tail if w.get('confidence') is not None]
        signs = [bool(confidences) and sum(confidences) / len(confidences) < 70,
                 sum(not .6 * height <= w['height'] <= 1.5 * height for w in tail) * 2 >= len(tail),
                 not any(sum(ch.isalpha() for ch in w['text']) >= 3 for w in tail)]
        if sum(signs) >= 2 and index >= 2:
            return words[:index]
    return words


def collect(lines):
    """Label-anchored raw values with the source line(s) of each value."""
    found = {}
    order = [_trim_trailing_noise(line) for line in lines]
    index = 0
    while index < len(order):
        line = order[index]
        field, value = labelled(_text(line))
        index += 1
        if field is None:
            continue
        parts, source = [value], [line]
        if field == 'cong_trinh_hien_tai':
            # A wrapped place name continues on unlabelled lines just below, in the
            # same text column. Fragments outside the column are skipped, not joined.
            while index < len(order) and len(parts) < 3:
                following = order[index]
                text = _strip_bullet(_text(following))
                if labelled(text)[0] or START.match(fold_keep(text)) or not _continuation(source[-1], following):
                    break
                index += 1
                if _aligned(line, following):
                    parts.append(text); source.append(following)
            joined = _nfc(' '.join(parts))
            inline = INLINE_START.search(fold_keep(joined))
            if inline:
                found.setdefault('ngay_bat_dau_cong_tac', (joined[inline.start():], source[-1:], 'inline'))
                joined = joined[:inline.start()]
            elif index < len(order) and START.match(fold_keep(_strip_bullet(_text(order[index])))) \
                    and _continuation(source[-1], order[index]) and _aligned(line, order[index]):
                found.setdefault('ngay_bat_dau_cong_tac', (_strip_bullet(_text(order[index])), [order[index]], 'next_line'))
                index += 1
            parts = [joined]
        if field in found:
            found[field] = None  # the same label twice: conflicting evidence
            continue
        found[field] = (' '.join(parts), source, 'label')
    return found


def _reread_value(field, text, continuation):
    """Value part of a re-read line. A label mask may drop the (coloured) label, so
    an unlabelled read without ':' is taken as the value itself."""
    text = _nfc(text)
    if continuation:
        return clean_value(_strip_bullet(text)) or None
    got, value = labelled(text)
    if got != field:
        value = re.split(r'[:：]', text, maxsplit=1)[1] if (':' in text or '：' in text) else _strip_bullet(text)
    if field == 'cong_trinh_hien_tai':
        inline = INLINE_START.search(fold_keep(value))
        if inline:
            value = value[:inline.start()]
    return clean_value(value) or None


EXPERIENCE_SENTENCE = re.compile(
    r'\bco\s+(?:(\d{1,2})\s*nam(?:\s+(\d{1,2})\s*thang)?|(\d{1,2})\s*thang)\s+kinh\b(\s+nghiem\b)?')
NAME_MENTION = re.compile(r'^(?:anh|chi)\s+(.+?)\s+(?:da|la|hien|co|duoc)\b')


def _panel_lines(lines):
    """Unlabelled lines in the text column of the labelled biography block."""
    anchors = [line for line in lines if labelled(_text(line))[0]]
    if not anchors:
        return []
    height = sorted(max(w['height'] for w in line) for line in anchors)[len(anchors) // 2]
    left = sorted(min(w['left'] for w in line) for line in anchors)[len(anchors) // 2]
    top = min(min(w['top'] for w in line) for line in anchors)
    bottom = max(max(w['top'] + w['height'] for w in line) for line in anchors) + 4 * height
    return [line for line in lines if not labelled(_text(line))[0]
            and abs(min(w['left'] for w in line) - left) <= 2 * height and top <= min(w['top'] for w in line) <= bottom]


def experience_sentence(lines):
    """"… đã có 8 năm 6 tháng kinh nghiệm …" inside the biography column.

    Returns (value, source line, complete, duration) or None. The duration must
    be followed directly by "kinh"; years of birth, dates and project years have
    four digits or no "kinh" after them and never match."""
    panel = sorted(_panel_lines(lines), key=lambda line: min(w['top'] for w in line))
    hits = []
    for index, line in enumerate(panel):
        text = _strip_bullet(_text(line))
        following = _strip_bullet(_text(panel[index + 1])) if index + 1 < len(panel) else ''
        match = EXPERIENCE_SENTENCE.search(fold_keep(text + ' ' + following).lower())
        if not match or match.start() >= len(text):
            continue
        years, months, only_months, nghiem = match.groups()
        duration = (int(years), int(months) if months else 0) if years else (0, int(only_months))
        hits.append((duration, line, bool(nghiem)))
    if not hits or len({h[0] for h in hits}) > 1:
        return None if not hits else 'conflict'
    duration, line, complete = hits[0]
    return _format_duration(duration), line, complete, duration


def _format_duration(duration):
    years, months = duration
    return ' '.join(part for part in (f'{years} năm' if years else '', f'{months} tháng' if months else '') if part)


def _duration_of(text):
    match = EXPERIENCE_SENTENCE.search(fold_keep(_nfc(text or '')).lower())
    if not match:
        return None
    years, months, only_months, _ = match.groups()
    return (int(years), int(months) if months else 0) if years else (0, int(only_months))


def name_mentions(lines):
    """Given names written in the biography text ("Anh <tên> đã có …"). Evidence
    for the reviewer only; never used to fill or change the name field."""
    found = []
    for line in _panel_lines(lines):
        text = _nfc(_strip_bullet(_text(line)))
        match = NAME_MENTION.match(fold_keep(text).lower())
        if match:
            value = text[match.start(1):match.end(1)].strip()
            words = value.split()
            if 1 <= len(words) <= 4 and all(word[:1].isupper() for word in words) and value not in found:
                found.append(value)
    return found


# Line re-reads, in order: a grayscale crop and a white-stroke mask. Both must
# match the page read for acceptance; otherwise they feed the best guess.
LINE_READS = (('gray', 'vie+eng'), ('white', 'vie'))


def _best_guess(general, reads):
    """Word-wise majority over reads with the page read's word count.

    Only used for a value that stays in REVIEW. Ties keep the grayscale line
    word (line crops kept Vietnamese marks more often than the page read)."""
    words = general.split()
    same = [r.split() for r in reads if r and len(r.split()) == len(words)]
    if not same:
        return general
    gray = same[0] if reads and reads[0] and len(reads[0].split()) == len(words) else None
    guess = []
    for index, word in enumerate(words):
        votes = [word] + [r[index] for r in same]
        best = max(votes, key=votes.count)
        tied = [v for v in set(votes) if votes.count(v) == votes.count(best)]
        guess.append(best if len(tied) == 1 else (gray[index] if gray else word))
    return ' '.join(guess)


def extract_profile(lines, *, image=None, read_line=None, budget_calls=8):
    """lines: spatial OCR lines (lists of word dicts). read_line(box, lang, mode) -> text.

    A text value is accepted only when the full-page read, the grayscale line
    read and the white-stroke line read are all identical. Any difference keeps
    the field in REVIEW (two reads were seen to agree on a wrong tone mark)."""
    trimmed = [_trim_trailing_noise(line) for line in lines]
    found = collect(trimmed)
    fields = dict.fromkeys(FIELDS)
    review = dict.fromkeys(FIELDS, False)
    evidence = {}
    calls = 0
    if 'kinh_nghiem' not in found:
        # No "Kinh nghiệm:" label: a sentence in the biography column may state it.
        sentence = experience_sentence(trimmed)
        if sentence == 'conflict':
            review['kinh_nghiem'] = True
            evidence['kinh_nghiem'] = {'method': 'sentence', 'reason': 'sentences_disagree'}
        elif sentence:
            value, line, complete, duration = sentence
            reads, durations = {'general': _text(line)}, [duration]
            if image is not None and read_line is not None:
                for mode, lang in LINE_READS:
                    if calls + 1 > budget_calls:
                        break
                    calls += 1
                    try:
                        text = read_line(_line_box(line, image.size), lang, mode)
                    except Exception:
                        text = ''
                    reads[f'{mode}:{lang}'] = text
                    durations.append(_duration_of(text))
            # Accepted only when the phrase reads "kinh nghiệm" in full and every
            # independent read gives the same numbers; otherwise REVIEW.
            if image is not None and read_line is not None:
                agreed = complete and len(durations) == 1 + len(LINE_READS) and len(set(durations)) == 1
            else:
                agreed = complete
            fields['kinh_nghiem'] = value
            review['kinh_nghiem'] = not agreed
            evidence['kinh_nghiem'] = {'method': 'sentence', 'agreed': agreed, 'phrase_complete': complete,
                                       'reads': reads, 'durations': [list(d) if d else None for d in durations]}
    for field in FIELDS:
        entry = found.get(field, 'missing')
        if entry == 'missing':
            continue
        if entry is None:
            review[field] = True
            evidence[field] = {'reason': 'label_repeated_with_conflicting_values'}
            continue
        raw, source, method = entry
        if field in ('ngay_sinh', 'ngay_bat_dau_cong_tac'):
            value, seen = parse_date(raw)
            fields[field] = value
            review[field] = seen and value is None
            if field == 'ngay_sinh' and value and not 1940 <= int(value[:4]) <= date.today().year - 14:
                fields[field], review[field] = None, True
            evidence[field] = {'method': method, 'reads': {'general': clean_value(raw)}}
            continue
        if field == 'so_dien_thoai':
            value = parse_phone(raw)
            fields[field] = value
            review[field] = value is None and bool(re.search(r'\d{3}', raw))
            evidence[field] = {'method': method, 'reads': {'general': clean_value(raw)}}
            continue
        general = clean_value(raw)
        reads = {}
        chosen, agreed = general, image is None  # text-only transcripts carry no second read
        if image is not None and read_line is not None and general:
            for mode, lang in LINE_READS:
                if calls + len(source) > budget_calls:
                    break
                texts = []
                for position, line in enumerate(source):
                    calls += 1
                    try:
                        text = read_line(_line_box(line, image.size), lang, mode)
                    except Exception:
                        text = ''
                    texts.append(_reread_value(field, text, position > 0))
                value = ' '.join(texts) if all(texts) else None
                if value and field == 'cong_trinh_hien_tai':
                    # Same cut as the page read: "từ ngày …" on a wrapped line is the start date.
                    inline = INLINE_START.search(fold_keep(value))
                    value = clean_value(value[:inline.start()]) if inline else value
                reads[f'{mode}:{lang}'] = value or None
            # All three independent pipelines must agree. Page + grayscale line alone
            # were seen to agree on the same lost tone mark ("Sai Gòn" for "Sài Gòn").
            agreed = reads.get('gray:vie+eng') == general and reads.get('white:vie') == general
            if not agreed:
                chosen = _best_guess(general, list(reads.values()))
        fields[field] = chosen or None
        review[field] = bool(chosen) and not agreed
        evidence[field] = {'method': method, 'agreed': agreed, 'reads': {'general': general, **reads}}
    if fields['kinh_nghiem'] and len(fields['kinh_nghiem']) > 100:
        fields['kinh_nghiem'], review['kinh_nghiem'] = None, True
    for key in ('chuyen_nganh', 'cong_trinh_hien_tai'):
        if fields[key] and len(fields[key]) > 250:
            fields[key], review[key] = None, True
    warnings = ['Cần đối chiếu ' + LABEL_NAMES[k] + ' với ảnh gốc.' for k in FIELDS if review[k]]
    return fields, review, warnings, {'version': VERSION, 'fields': evidence, 'line_ocr_passes': calls,
                                      'name_mentions': name_mentions(trimmed)}


def extract_profile_text(text):
    """Text-only transcripts: one OCR text line per line, no geometry or image."""
    lines = []
    for index, row in enumerate(line for line in (text or '').splitlines() if line.strip()):
        lines.append([{'text': word, 'left': 0, 'top': index * 40, 'width': 10, 'height': 30} for word in row.split()])
    return extract_profile(lines)
