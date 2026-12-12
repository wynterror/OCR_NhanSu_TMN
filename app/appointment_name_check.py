"""Consistency check for the Article-1 appointee name (Bổ nhiệm only).

A decision repeats the appointee's name several times (title, Article 1, later
articles). When Tesseract reads the Article-1 occurrence with a diacritic that a
strict majority of the other occurrences does not share, the Article-1 name line
is OCR'd again from the original pixels with a few fixed, light variants.

* The value can only change to a spelling that the re-reads of the Article-1
  region produced unanimously AND that the document's other occurrences agree
  on. Base letters never change; nothing is taken from a dictionary or rule.
* Any triggered record is REVIEW with an explicit warning, changed or not.
* Not triggered (consistent or Article-1 is the majority): v0.5.8 behaviour,
  no extra OCR.

Measured 2026-12-10 on labelled appointments (see docs/OPTIMIZATION_PLAN.md).
"""
from collections import Counter
import unicodedata

from PIL import ImageOps
import pytesseract
from pytesseract import Output

from app.ocr import configure_tesseract
from app.parser import _article_region, _fold

VERSION = 'article1-name-consistency-v1'
# Chosen on the development images only (lowest cost among dev-optimal sets).
VARIANTS = (('color', 6), ('gray', 6), ('gray', 7))
CHANGED_WARNING = ('Họ tên ở Điều 1 được đọc lại theo vùng ảnh và khớp các lần xuất hiện khác '
                   'trong văn bản; cần đối chiếu dấu với ảnh gốc.')
CONFLICT_WARNING = 'Họ tên ở Điều 1 có dấu khác các lần xuất hiện khác trong văn bản; cần đối chiếu ảnh gốc.'
PUNCTUATION = ',.;:'


def _key(text):
    return unicodedata.normalize('NFC', text.rstrip(PUNCTUATION)).casefold()


def name_occurrences(text, words, name):
    """Word chunks whose folded text equals the folded name, in reading order."""
    target = _fold(name).split()
    found = []
    usable = [w for w in words or () if all(k in w for k in ('text', 'start', 'left', 'top', 'width', 'height'))]
    for i in range(len(usable) - len(target) + 1):
        chunk = usable[i:i + len(target)]
        if [_fold(w['text']).strip(PUNCTUATION) for w in chunk] == target:
            found.append(chunk)
    return found


def _reread(image, box, mode, psm, timeout):
    left, top, right, bottom = box
    height = bottom - top
    crop_box = (int(max(0, left - height * .5)), int(max(0, top - height * .35)),
                int(min(image.width, right + height * .5)), int(min(image.height, bottom + height * .25)))
    crop = image.crop(crop_box)
    try:
        prepared = ImageOps.grayscale(crop) if mode == 'gray' else crop.convert('RGB')
        try:
            data = pytesseract.image_to_data(prepared, lang='vie', config=f'--oem 1 --psm {psm}',
                                             output_type=Output.DICT, timeout=timeout)
        finally:
            if prepared is not crop:
                prepared.close()
    finally:
        crop.close()
    return [unicodedata.normalize('NFC', str(w).strip()) for w in data['text'] if str(w).strip()]


def check_article1_name(ocr, image, fields, *, timeout=5):
    """Returns (evidence, warning or None); may update fields['ho_ten']."""
    name = fields.get('ho_ten')
    if not name or image is None:
        return None, None
    text = unicodedata.normalize('NFC', ocr.text or '').replace('\r\n', '\n')
    article, _, offset = _article_region(text)
    if not article:
        return None, None
    chunks = name_occurrences(text, getattr(ocr, 'words', []), name)
    article_chunks = [c for c in chunks if c[0]['start'] >= offset]
    if not article_chunks:
        return {'version': VERSION, 'decision': 'article1_occurrence_not_found'}, None
    article_chunk = article_chunks[0]
    others = [_key(' '.join(w['text'] for w in c)) for c in chunks if c is not article_chunk]
    evidence = {'version': VERSION, 'occurrences': len(chunks)}
    if not others:
        return {**evidence, 'decision': 'single_occurrence'}, None
    majority, votes = Counter(others).most_common(1)[0]
    if votes * 2 <= len(others) or majority == _key(name):
        return {**evidence, 'decision': 'article1_consistent_or_majority'}, None
    scale = getattr(ocr, 'scale', 1) or 1
    box = (min(w['left'] for w in article_chunk) / scale, min(w['top'] for w in article_chunk) / scale,
           max(w['left'] + w['width'] for w in article_chunk) / scale,
           max(w['top'] + w['height'] for w in article_chunk) / scale)
    target = _fold(name).split()
    configure_tesseract()
    reads = []
    for mode, psm in VARIANTS:
        try:
            tokens = _reread(image, box, mode, psm, timeout)
        except Exception:
            tokens = []
        spelling = None
        for i in range(len(tokens) - len(target) + 1):
            chunk = tokens[i:i + len(target)]
            if [_fold(t).strip(PUNCTUATION) for t in chunk] == target:
                spelling = ' '.join(chunk).rstrip(PUNCTUATION)
                break
        reads.append(spelling)
    evidence.update(article1=name, others=others, rereads=reads, variants=[list(v) for v in VARIANTS],
                    article1_box=[round(v, 1) for v in box])
    unanimous = all(reads) and len({_key(r) for r in reads}) == 1
    if unanimous and _key(reads[0]) == majority and _fold(reads[0]) == _fold(name):
        fields['ho_ten'] = reads[0]
        evidence['decision'] = 'changed_to_reread_and_document_majority'
        return evidence, CHANGED_WARNING
    evidence['decision'] = 'conflict_kept_article1'
    return evidence, CONFLICT_WARNING
