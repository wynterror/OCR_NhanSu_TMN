"""Conservative lexical classifier, independent of all field extractors.

Scores measure normalized anchor similarity, NOT probability or OCR accuracy.
No names, colours, portraits, or company logos participate in classification.
"""
from dataclasses import dataclass, asdict
from difflib import SequenceMatcher
import re
import unicodedata

TRANSFER = 'TRANSFER_DECISION'
NEW_EMPLOYEE = 'NEW_EMPLOYEE'
UNKNOWN = 'UNKNOWN'
APPOINTMENT = 'APPOINTMENT_DECISION'
CONCURRENT = 'CONCURRENT_APPOINTMENT_DECISION'  # Kiêm nhiệm
DOCUMENT_TYPES = (TRANSFER, NEW_EMPLOYEE, UNKNOWN, APPOINTMENT, CONCURRENT)
SUPPORTED_TYPES = (TRANSFER, NEW_EMPLOYEE, APPOINTMENT, CONCURRENT)
TRANSFER_ANCHOR = 've viec dieu chuyen cong tac'
WELCOME_ANCHOR = 'chao mung nhan su moi'
APPOINTMENT_ANCHOR = 've viec bo nhiem'
CONCURRENT_ANCHOR = 've viec kiem nhiem'
CLASSIFIER_VERSION = 'anchors-v5'


def fold(text):
    text = unicodedata.normalize('NFD', (text or '').casefold()).replace('đ', 'd')
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^a-z0-9]+', ' ', text).strip()


@dataclass
class Classification:
    document_type: str
    classification_status: str
    confidence: float | None
    matched_anchor: str | None
    extractor: str | None
    possible_types: list[str]
    evidence: list[str]
    method: str = 'normalized_anchor_similarity'
    confidence_is_probability: bool = False
    version: str = CLASSIFIER_VERSION

    def to_dict(self):
        return asdict(self)


def anchor_score(text, anchor):
    normalized = fold(text)
    if anchor.replace(' ', '') in normalized.replace(' ', ''):
        return 1.0
    words, target = normalized.split()[:120], anchor.replace(' ', '')
    length = len(anchor.split())
    best = 0.0
    for count in range(max(2, length - 2), length + 3):
        for i in range(max(0, len(words) - count + 1)):
            best = max(best, SequenceMatcher(None, target, ''.join(words[i:i+count]), autojunk=False).ratio())
    return round(best, 4)


def classify_document(text, *, ocr_words=None, image_height=None):
    original = unicodedata.normalize('NFC', text or '')
    # Stop title matching before articles; do not classify by quoted text in 2/3.
    boundary = re.search(r'(?im)^\s*(?:điều|dieu)\s*[123il]\s*[.:．]', original)
    title = original[:boundary.start()] if boundary else original[:2500]
    # Geometry corroborates text; never discard a captured heading merely
    # because a layout/box places it outside a guessed top-page percentage.
    title_views = [title]
    if ocr_words and image_height:
        top_text = ' '.join(w.get('text', '') for w in ocr_words
                            if w.get('top', image_height) < image_height * .45)
        # Never replace a reliably bounded title with text extending into articles.
        if not boundary and top_text.strip():
            title_views.append(top_text[:2500])
    transfer_score = max(anchor_score(view, TRANSFER_ANCHOR) for view in title_views)
    welcome_score = max(anchor_score(view, WELCOME_ANCHOR) for view in title_views)
    normalized = fold(original[:20000])
    article = re.search(r'(?im)^\s*(?:điều|dieu)\s*[1il]\s*[.:．]([^\n]*(?:\n(?!\s*(?:điều|dieu)\s*[23]\s*[.:．])[^\n]*)*)', original)
    article_transfer = bool(article and 'dieu chuyen' in fold(article.group()))
    corroborated_article = article_transfer and ('quyet dinh' in normalized or bool(
        re.search(r'(?im)^\s*(?:điều|dieu)\s*2\s*[.:．]', original)))
    transfer = transfer_score >= .9 or corroborated_article
    welcome = welcome_score >= .9
    appointment_title = any(re.search(r'\bve viec bo nhiem\b', fold(view)) for view in title_views)
    appointment_clause = bool(article and re.match(r'dieu 1 bo nhiem\b', fold(article.group())))
    appointment = ((appointment_title and (appointment_clause or 'quyet dinh' in fold(title)))
                   or (appointment_clause and bool(re.search(r'\bquyet\s*dinh\b', fold(title)))))
    # Kiêm nhiệm: the title is the primary evidence ("về việc kiêm nhiệm", tolerant of
    # line breaks, punctuation and missing marks because fold() collapses them);
    # Article 1 "nay kiêm" corroborates. "kiểm tra" folds to "kiem tra" and never matches.
    concurrent_title = any(re.search(r'\b(?:ve viec kiem ?nhiem|kiem ?nhiem cong tac)\b', fold(view)) for view in title_views)
    concurrent_clause = bool(article and re.search(r'\bnay ?kiem\b(?! tra\b)', fold(article.group())))
    concurrent = concurrent_title
    matches = [kind for kind, found in zip(SUPPORTED_TYPES, (transfer, welcome, appointment, concurrent)) if found]
    if len(matches) > 1:
        return Classification(UNKNOWN, 'REVIEW', None, None, None, matches, ['conflicting_document_anchors'])
    if welcome:
        return Classification(NEW_EMPLOYEE, 'CONFIRMED', welcome_score, WELCOME_ANCHOR,
                              'new_employee_extractor', [NEW_EMPLOYEE], ['welcome_title'])
    if transfer:
        return Classification(TRANSFER, 'CONFIRMED', transfer_score if transfer_score >= .9 else None,
                              TRANSFER_ANCHOR if transfer_score >= .9 else 'dieu 1 + dieu chuyen',
                              'existing_transfer_extractor', [TRANSFER],
                              ['transfer_title'] if transfer_score >= .9 else ['article_1_and_decision_structure'],
                              method='normalized_anchor_similarity' if transfer_score >= .9 else 'article_structure')
    if concurrent:
        # Title alone is enough to propose Kiêm nhiệm; the record is always REVIEW and
        # a missing Article-1 clause is reported to the reviewer.
        return Classification(CONCURRENT, 'CONFIRMED', 1.0, CONCURRENT_ANCHOR, 'concurrent_extractor',
                              [CONCURRENT], ['concurrent_title', 'article_1_nay_kiem' if concurrent_clause
                                             else 'article_1_nay_kiem_missing'])
    if concurrent_clause:
        # "nay kiêm" without the title is not enough evidence: review instead of guessing.
        return Classification(UNKNOWN, 'REVIEW', None, None, None, [CONCURRENT], ['concurrent_clause_without_title'])
    if appointment:
        return Classification(APPOINTMENT, 'CONFIRMED', 1.0 if appointment_title else None,
                              APPOINTMENT_ANCHOR if appointment_title else 'dieu 1 + bo nhiem',
                              'appointment_extractor', [APPOINTMENT], ['appointment_title' if appointment_title else 'article_1_and_decision_structure'],
                              method='normalized_anchor_similarity' if appointment_title else 'article_structure')
    return Classification(UNKNOWN, 'REVIEW', max(transfer_score, welcome_score), None, None,
                          list(SUPPORTED_TYPES), ['insufficient_document_evidence'])
