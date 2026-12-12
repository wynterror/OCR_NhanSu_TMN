"""One OCR result -> classifier -> exactly one extractor; no database access."""
from dataclasses import dataclass
from time import perf_counter

from app.appointment_extractor import FIELDS as APPOINTMENT_FIELDS, VERSION as APPOINTMENT_VERSION, clean_source, extract_appointment, signing_region
from app.document_classifier import Classification, classify_document, TRANSFER, NEW_EMPLOYEE, APPOINTMENT, CONCURRENT, UNKNOWN
from app.concurrent_extractor import FIELDS as CONCURRENT_FIELDS, VERSION as CONCURRENT_VERSION, extract_concurrent
from app.new_employee_extractor import extract_new_employee, VERSION as EMPLOYEE_VERSION
from app.parser import extract_article_1, redact_email

TRANSFER_FIELDS = ('ho_ten','chuc_vu','so_dien_thoai','cong_trinh_hien_tai','cong_trinh_dieu_chuyen','ngay_dieu_chuyen')
EMPLOYEE_FIELDS = ('ho_ten','chuc_vu','ngay_gia_nhap')
# Optional poster biography (form/API only; the 5-column Excel sheet is unchanged).
EMPLOYEE_PROFILE_FIELDS = ('ngay_sinh', 'chuyen_nganh', 'kinh_nghiem', 'cong_trinh_hien_tai', 'ngay_bat_dau_cong_tac', 'so_dien_thoai')
EXTRACTORS = {TRANSFER: 'existing_transfer_extractor', NEW_EMPLOYEE: 'new_employee_extractor', APPOINTMENT: 'appointment_extractor',
              CONCURRENT: 'concurrent_extractor'}
# Transfer: the 6 exported fields plus current role and email (form/API only;
# the 7-column Excel sheet is unchanged).
TRANSFER_REQUIRED = ('ho_ten', 'chuc_vu', 'cong_trinh_hien_tai', 'cong_trinh_dieu_chuyen', 'ngay_dieu_chuyen')
FIELDS_BY_TYPE = {TRANSFER: TRANSFER_FIELDS + ('chuc_vu_cu', 'email'), NEW_EMPLOYEE: EMPLOYEE_FIELDS + EMPLOYEE_PROFILE_FIELDS, APPOINTMENT: APPOINTMENT_FIELDS, CONCURRENT: CONCURRENT_FIELDS, UNKNOWN: ()}


@dataclass
class ProcessingResult:
    classification: Classification
    fields: dict
    status: str
    warnings: list
    raw_text: str
    article1_text: str
    ocr_json: dict
    metrics: dict


def process_ocr_result(ocr, *, image_height=None, manual_type=None, image=None):
    started = perf_counter()
    words = getattr(ocr, 'words', [])
    classification = classify_document(ocr.text, ocr_words=words, image_height=image_height)
    if manual_type:
        if manual_type not in EXTRACTORS:
            raise ValueError('Unsupported manual document type')
        classification = Classification(manual_type, 'CONFIRMED', None, None,
            EXTRACTORS[manual_type],
            [manual_type], ['manual_type_confirmation'], method='manual')
    classified = perf_counter()
    fields, warnings, status, raw, article = {}, [], 'REVIEW', '', ''
    version = None
    employee_evidence = None
    signing = None
    name_check = None
    concurrent_review = None
    if classification.document_type == TRANSFER:
        # Article 1 transfer extraction (v2: current role, email, destination place
        # not prefixed by "công trình"). Classification never contributes field values.
        parsed = extract_article_1(ocr.text, ocr_words=words)
        fields, warnings, status = parsed.fields, parsed.warnings, parsed.status
        raw, article, version = redact_email(ocr.text), parsed.article1_text, 'article1-transfer-v2'
    elif classification.document_type == APPOINTMENT:
        parsed = extract_appointment(ocr.text, words=words, image=image, scale=getattr(ocr, 'scale', 1))
        fields, warnings, status = dict(parsed.fields), list(parsed.warnings), parsed.status
        raw, article, version = clean_source(ocr.text), parsed.article1_text, APPOINTMENT_VERSION
        # Article-1 name vs the document's other occurrences of the same name.
        from app.appointment_name_check import check_article1_name
        name_check, name_warning = check_article1_name(ocr, image, fields)
        if name_warning:
            warnings.append(name_warning)
            status = 'REVIEW'
        # Review aid only: where the letterhead date line is in the original image.
        signing = signing_region(ocr.text, words, scale=getattr(ocr, 'scale', 1),
                                 image_size=image.size if image is not None else None)
    elif classification.document_type == CONCURRENT:
        parsed = extract_concurrent(ocr.text, words=words,
                                    title_only='article_1_nay_kiem_missing' in classification.evidence)
        fields, warnings, status = dict(parsed.fields), list(parsed.warnings), parsed.status
        raw, article, version = clean_source(ocr.text), parsed.article1_text, CONCURRENT_VERSION
        # Same name-consistency evidence as Bổ nhiệm (the name repeats in the decision).
        from app.appointment_name_check import check_article1_name
        name_check, name_warning = check_article1_name(ocr, image, fields)
        if name_warning:
            warnings.insert(len(warnings) - 1, name_warning)
        # Field-level review hints for the form. Project names lost Vietnamese
        # marks on most samples, so they are always flagged for comparison.
        concurrent_review = {key: not fields.get(key) for key in ('ho_ten', 'chuc_vu', 'chuc_vu_kiem_nhiem', 'ngay_hieu_luc')}
        concurrent_review.update(cong_trinh_hien_tai=True, cong_trinh_kiem_nhiem=True,
                                 so_dien_thoai=any('SĐT' in w for w in warnings),
                                 email=any(w.startswith('Email') for w in warnings))
    elif classification.document_type == NEW_EMPLOYEE:
        if image is not None:
            from app.employee_roi_ocr import extract_employee_image, VERSION
            parsed,employee_evidence = extract_employee_image(image,ocr)
            version = VERSION
        else:
            # Text-only compatibility helper for labelled transcripts, not the
            # image-upload path. Runtime always supplies the original image.
            parsed = extract_new_employee(ocr.text, ocr_words=words)
            version = EMPLOYEE_VERSION
            from app.employee_profile import extract_profile_text
            profile, _, profile_warnings, _ = extract_profile_text(ocr.text)
            parsed.fields.update(profile)
            parsed.warnings.extend(profile_warnings)
            if profile_warnings:
                parsed.status = 'REVIEW'
        fields, warnings, status = parsed.fields, parsed.warnings, parsed.status
        raw = parsed.source_text
    else:
        warnings = ['Chưa xác định loại tài liệu — vui lòng kiểm tra và xác nhận loại.']
        # Unknown documents retain the original image, not unrelated personal
        # text. Manual confirmation runs bounded OCR on that original if needed.
    finished = perf_counter()
    ocr_ms = round(getattr(ocr, 'seconds', 0) * 1000, 3)
    metrics = {'classification_ms': round((classified-started)*1000, 3),
        'ocr_ms': ocr_ms, 'extraction_ms': round((finished-classified)*1000, 3),
        'total_processing_ms': round(ocr_ms+(finished-started)*1000, 3),
        'document_type': classification.document_type, 'ocr_status': status,
        'extractor_version': version, 'ocr_passes': 1 + (employee_evidence['roi_ocr_passes'] if employee_evidence else 0)}
    snapshot = {'engine':'tesseract','languages':getattr(ocr,'language',None),
        'psm':getattr(ocr,'psm',3),'confidence':ocr.confidence,
        'article1_text':article,'fields':fields,'warnings':warnings,
        'extractor_version':version}
    if classification.document_type == APPOINTMENT:
        snapshot['signing_region'] = signing
    if concurrent_review is not None:
        snapshot['field_review'] = concurrent_review
    if classification.document_type in (APPOINTMENT, CONCURRENT):
        if name_check:
            snapshot['name_check'] = name_check
            metrics['name_rereads'] = len(name_check.get('rereads') or [])
    if employee_evidence:
        snapshot['employee_information'] = employee_evidence
        metrics['roi_ms'] = employee_evidence['roi_ms']
    return ProcessingResult(classification,fields,status,warnings,raw,article,snapshot,metrics)
