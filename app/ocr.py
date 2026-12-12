"""Tesseract document OCR with word offsets for conservative KIE review."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os
import shutil
import sys
import threading
import time
import unicodedata

import pytesseract
from PIL import Image
from pytesseract import Output


def configure_tesseract():
    custom = os.environ.get('TESSERACT_CMD', '').strip().strip('"')
    options = [custom] if custom else []
    if sys.platform == 'win32':
        options += [r'C:\Program Files\Tesseract-OCR\tesseract.exe', r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe']
    for item in options:
        if item and Path(item).is_file():
            pytesseract.pytesseract.tesseract_cmd = item
            return
    found = shutil.which('tesseract')
    if found:
        pytesseract.pytesseract.tesseract_cmd = found


configure_tesseract()


_LANGUAGE_TTL = 300.0
_language_cache: tuple[float, tuple[str, ...]] | None = None
_language_lock = threading.Lock()


def available_languages(*, refresh: bool = False) -> list[str]:
    """Installed Tesseract languages.

    Each lookup spawns ``tesseract --list-langs``; it ran before every OCR pass.
    A successful result is cached briefly; a failure is never cached, so a
    fixed installation is picked up on the next call.
    """
    global _language_cache
    with _language_lock:
        cached = _language_cache
    if not refresh and cached and time.monotonic() - cached[0] < _LANGUAGE_TTL:
        return list(cached[1])
    try:
        languages = list(pytesseract.get_languages(config=''))
    except (OSError, pytesseract.TesseractNotFoundError):
        languages = []
    with _language_lock:
        _language_cache = (time.monotonic(), tuple(languages)) if languages else None
    return languages


@dataclass
class OCRResult:
    text: str
    confidence: float | None
    words: list[dict]
    language: str
    psm: int
    seconds: float
    scale: int


def ocr_image_details(image: Image.Image, *, psm: int = 3) -> OCRResult:
    langs = available_languages()
    if 'vie' not in langs:
        raise RuntimeError('Tesseract chưa có bộ ngôn ngữ vie.traineddata. Hãy cài tiếng Việt theo README.')
    language = 'vie+eng' if 'eng' in langs else 'vie'
    scale = 2 if image.width < 1000 and image.width * image.height * 4 <= 20_000_000 else 1
    prepared = image.resize((image.width * 2, image.height * 2), Image.Resampling.LANCZOS) if scale == 2 else image
    started = time.perf_counter()
    try:
        # PSM 3 segments a whole administrative page. Preserve the input pixels;
        # contrast/threshold changes require a measured benefit before adoption.
        data = pytesseract.image_to_data(prepared, lang=language, config=f'--oem 1 --psm {psm}',
                                        output_type=Output.DICT, timeout=50)
    finally:
        if prepared is not image:
            prepared.close()
    lines = {}
    for index, value in enumerate(data['text']):
        word = unicodedata.normalize('NFC', str(value).strip())
        if not word:
            continue
        key = tuple(int(data[field][index]) for field in ('page_num', 'block_num', 'par_num', 'line_num'))
        lines.setdefault(key, []).append({
            'text': word, 'confidence': float(data['conf'][index]),
            'left': int(data['left'][index]), 'top': int(data['top'][index]),
            'width': int(data['width'][index]), 'height': int(data['height'][index]),
        })
    text_parts = []
    words = []
    position = 0
    # Keep Tesseract's page/block/paragraph/line flow; do not globally mix columns by y/x.
    for key in sorted(lines):
        if text_parts:
            text_parts.append('\n')
            position += 1
        for index, word in enumerate(sorted(lines[key], key=lambda item: item['left'])):
            if index:
                text_parts.append(' ')
                position += 1
            words.append({**word, 'start': position, 'end': position + len(word['text'])})
            text_parts.append(word['text'])
            position += len(word['text'])
    confidences = [word['confidence'] for word in words if word['confidence'] >= 0]
    return OCRResult(''.join(text_parts), round(sum(confidences) / len(confidences), 1) if confidences else None,
                     words, language, psm, time.perf_counter() - started, scale)


def ocr_image(image: Image.Image) -> tuple[str, float | None]:
    """Keep the existing public text/confidence contract for callers."""
    result = ocr_image_details(image)
    return result.text, result.confidence
