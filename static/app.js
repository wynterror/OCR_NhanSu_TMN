'use strict';

const $ = (id) => document.getElementById(id);
const KEYS = ['ho_ten', 'chuc_vu', 'so_dien_thoai', 'cong_trinh_hien_tai', 'cong_trinh_dieu_chuyen', 'ngay_dieu_chuyen'];
// Same 9 columns as the Excel sheet "Điều chuyển" (v0.6.5).
const HEADERS = ['STT', 'HỌ TÊN', 'CHỨC VỤ HIỆN TẠI', 'CÔNG TRÌNH HIỆN TẠI', 'CHỨC VỤ SAU ĐIỀU CHUYỂN', 'CÔNG TRÌNH SAU ĐIỀU CHUYỂN', 'NGÀY ĐIỀU CHUYỂN', 'SỐ ĐIỆN THOẠI', 'EMAIL'];
const TRANSFER_EXPORT_KEYS = ['ho_ten', 'chuc_vu_cu', 'cong_trinh_hien_tai', 'chuc_vu', 'cong_trinh_dieu_chuyen', 'ngay_dieu_chuyen', 'so_dien_thoai', 'email'];
const EMPLOYEE_KEYS = ['ho_ten', 'chuc_vu', 'ngay_gia_nhap'];
// Optional poster biography (v0.6.6): shown and editable in the form, not in the 5-column sheet.
const EMPLOYEE_PROFILE_KEYS = ['ngay_sinh', 'chuyen_nganh', 'kinh_nghiem', 'cong_trinh_hien_tai', 'ngay_bat_dau_cong_tac', 'so_dien_thoai'];
const EMPLOYEE_FORM_KEYS = [...EMPLOYEE_KEYS, ...EMPLOYEE_PROFILE_KEYS];
const EMPLOYEE_EXPORT_KEYS = [...EMPLOYEE_KEYS, 'cap_bac', ...EMPLOYEE_PROFILE_KEYS];
// Same 11 columns as the Excel sheet "Nhân viên mới" (v0.6.7): the first five keep their order.
const EMPLOYEE_HEADERS = ['STT', 'HỌ TÊN', 'CHỨC VỤ', 'NGÀY GIA NHẬP', 'CẤP BẬC', 'NGÀY SINH', 'CHUYÊN NGÀNH', 'KINH NGHIỆM', 'CÔNG TÁC TẠI', 'NGÀY BẮT ĐẦU CÔNG TÁC', 'SỐ ĐIỆN THOẠI'];
const APPOINTMENT_KEYS = ['ho_ten', 'chuc_vu_cu', 'chuc_vu_moi', 'cap_bac', 'ngay_ky', 'ngay_hieu_luc', 'so_dien_thoai'];
const APPOINTMENT_HEADERS = ['STT', 'HỌ TÊN', 'CHỨC VỤ CŨ', 'CHỨC VỤ MỚI', 'CẤP BẬC', 'NGÀY KÝ', 'NGÀY HIỆU LỰC', 'SỐ ĐIỆN THOẠI'];
// Kiêm nhiệm: the current role/project stays; the concurrent role/project is added beside it.
const CONCURRENT_KEYS = ['ho_ten', 'chuc_vu', 'cong_trinh_hien_tai', 'chuc_vu_kiem_nhiem', 'cong_trinh_kiem_nhiem', 'ngay_hieu_luc', 'so_dien_thoai', 'email'];
const CONCURRENT_HEADERS = ['STT', 'HỌ TÊN', 'CHỨC VỤ HIỆN TẠI', 'CÔNG TRÌNH HIỆN TẠI', 'CHỨC VỤ KIÊM NHIỆM', 'CÔNG TRÌNH KIÊM NHIỆM', 'NGÀY HIỆU LỰC', 'SỐ ĐIỆN THOẠI', 'EMAIL'];
const CLASSIFICATION_EVIDENCE = {concurrent_title: 'tiêu đề "Về việc kiêm nhiệm"', article_1_nay_kiem: 'Điều 1 có "nay kiêm"',
  article_1_nay_kiem_missing: 'Điều 1 chưa đọc thấy "nay kiêm" (cần kiểm tra)', manual_type_confirmation: 'người dùng xác nhận loại'};
const CONCURRENT_REQUIRED = ['ho_ten', 'chuc_vu', 'chuc_vu_kiem_nhiem', 'cong_trinh_kiem_nhiem', 'ngay_hieu_luc'];
const TYPE_NAMES = { TRANSFER_DECISION: 'Điều chuyển', NEW_EMPLOYEE: 'Nhân viên mới', UNKNOWN: 'Chưa xác định', APPOINTMENT_DECISION: 'Bổ nhiệm', CONCURRENT_APPOINTMENT_DECISION: 'Kiêm nhiệm' };
// Transfer form also shows the current role and email read from Article 1.
const TRANSFER_FORM_KEYS = [...KEYS, 'chuc_vu_cu', 'email'];
const TRANSFER_OPTIONAL = new Set(['so_dien_thoai', 'chuc_vu_cu', 'email']);
const TYPE_FIELDS = new Map([['TRANSFER_DECISION', TRANSFER_FORM_KEYS], ['NEW_EMPLOYEE', EMPLOYEE_FORM_KEYS], ['APPOINTMENT_DECISION', APPOINTMENT_KEYS], ['CONCURRENT_APPOINTMENT_DECISION', CONCURRENT_KEYS]]);
const TYPE_HEADERS = new Map([['TRANSFER_DECISION', HEADERS], ['NEW_EMPLOYEE', EMPLOYEE_HEADERS], ['APPOINTMENT_DECISION', APPOINTMENT_HEADERS], ['CONCURRENT_APPOINTMENT_DECISION', CONCURRENT_HEADERS]]);
const recordType = (record) => TYPE_FIELDS.has(record?.document_type) ? record.document_type : 'UNKNOWN';
const fieldKeys = (record) => TYPE_FIELDS.get(recordType(record)) || [];
const confirmedType = (record) => recordType(record) !== 'UNKNOWN' && record.classification_status === 'CONFIRMED' && (!record.classification?.document_type || record.classification.document_type === recordType(record));
const exportable = (record) => confirmedType(record) && !record.revoked_at && ['SUCCESS', 'VERIFIED'].includes(record.extraction_status || record.status) && (recordType(record) !== 'NEW_EMPLOYEE' || (record.grade_status === 'CONFIRMED' && record.cap_bac))
  && (recordType(record) !== 'CONCURRENT_APPOINTMENT_DECISION' || CONCURRENT_REQUIRED.every((key) => record[key]));
let gradeChoice = {manual:false, retained:false, confirmation:null, title:'', suggestion:null, pending:false, titleUnderReview:false};
let gradeRevision = 0;
let gradeTimer;
$('employeeOriginalBtn').addEventListener('click', () => { if (current?.id) openViewer(`/api/documents/${encodeURIComponent(current.id)}/image`, current.filename || 'Ảnh gốc'); });

function showGradeState(message) {
  const status = $('gradeState');
  if (status.textContent !== message) status.textContent = message;
}
const automaticGradeLabel = 'Đề xuất tự động theo chức vụ — cần xác nhận';
const suggestionLabel = (grade) => gradeChoice.titleUnderReview
  ? `Cấp ${grade} — Đề xuất theo chức vụ, cần xác nhận`
  : automaticGradeLabel;
const compareTitleHint = 'Chức vụ OCR cần đối chiếu với ảnh gốc.';
function resetGrade(record) {
  ++gradeRevision;
  clearTimeout(gradeTimer);
  const manual = record.grade_source === 'MANUAL';
  const retained = Boolean(record.cap_bac && (manual || ['CONFIRMED','REVIEW'].includes(record.grade_status)));
  const suggestion = record.grade_suggestion?.cap_bac || null;
  const titleUnderReview = record.grade_suggestion?.title_review_required ?? record.employee_information?.field_review?.chuc_vu ?? false;
  gradeChoice = {manual, retained, confirmation:null, title:record.chuc_vu || '', suggestion, pending:false, titleUnderReview};
  const selected = retained ? record.cap_bac : suggestion || record.cap_bac || '';
  $('capBac').value = selected;
  $('useGradeSuggestionBtn').hidden = !retained || !suggestion || (suggestion === record.cap_bac && record.grade_status === 'CONFIRMED');
  if (record.grade_status === 'CONFIRMED') showGradeState('Đã xác nhận · ' + (manual ? 'MANUAL' : 'Đối chiếu sơ đồ cấp bậc'));
  else if (retained) showGradeState(manual ? 'MANUAL — cần xác nhận lại' : 'Giữ cấp bậc đã lưu — cần xác nhận lại');
  else showGradeState(selected ? suggestionLabel(selected) : 'REVIEW · Chưa xác định cấp bậc');
  $('gradeHint').textContent = retained && suggestion
    ? `Đề xuất theo chức vụ hiện tại: Cấp ${suggestion}. ${titleUnderReview ? compareTitleHint : ''}`.trim()
    : selected ? (titleUnderReview ? compareTitleHint : 'Chỉ đưa vào Excel sau khi xác nhận và lưu.')
    : titleUnderReview || !record.chuc_vu
      ? 'Chức vụ chưa đủ bằng chứng. Kiểm tra ảnh hoặc chọn cấp bậc thủ công.'
      : 'Chưa xác minh được chức vụ hoặc chưa có quy tắc phù hợp. Bạn có thể chọn cấp bậc thủ công.';
}
async function suggestGrade() {
  const revision = ++gradeRevision, id = current?.id, title = $('chucVu').value.trim();
  gradeChoice.confirmation = null;
  try {
    const proposal = await request('/api/employee-grade/suggest', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({chuc_vu:title})});
    if (revision !== gradeRevision || current?.id !== id || $('chucVu').value.trim() !== title) return;
    gradeChoice.suggestion = proposal.cap_bac || null;
    gradeChoice.pending = false;
    gradeChoice.titleUnderReview = false;
    if (!gradeChoice.manual && !gradeChoice.retained) $('capBac').value = proposal.cap_bac || '';
    $('useGradeSuggestionBtn').hidden = !(proposal.cap_bac && (gradeChoice.manual || gradeChoice.retained));
    showGradeState(gradeChoice.manual ? 'MANUAL — giữ lựa chọn, cần xác nhận lại' : gradeChoice.retained ? 'Giữ cấp bậc đã xác nhận — cần xác nhận lại' : proposal.cap_bac ? automaticGradeLabel : 'REVIEW · Chưa xác định cấp bậc');
    $('gradeHint').textContent = proposal.cap_bac ? 'Đối chiếu sơ đồ: Cấp '+proposal.cap_bac+'. Kiểm tra ảnh trước khi xác nhận.' : 'Chưa có quy tắc rõ cho chức vụ này. Có thể chọn thủ công và lưu bản nháp.';
  } catch {
    if (revision !== gradeRevision) return;
    gradeChoice.pending = false;
    gradeChoice.suggestion = null;
    if (!gradeChoice.manual && !gradeChoice.retained) $('capBac').value = '';
    showGradeState('REVIEW · Chưa đối chiếu được cấp bậc. Vui lòng thử lại.');
  }
}
$('chucVu').addEventListener('input', () => {
  if (recordType(current) !== 'NEW_EMPLOYEE' || current.revoked_at) return;
  ++gradeRevision; gradeChoice.confirmation = null; gradeChoice.pending = true; clearTimeout(gradeTimer);
  $('useGradeSuggestionBtn').hidden = true;
  showGradeState('Chức vụ đã thay đổi — cần xác nhận lại cấp bậc');
  gradeTimer = setTimeout(suggestGrade, 250);
});
$('capBac').addEventListener('change', () => {
  if (recordType(current) !== 'NEW_EMPLOYEE') return;
  gradeChoice.manual = true; gradeChoice.retained = false; gradeChoice.confirmation = null;
  showGradeState('MANUAL — lựa chọn thủ công, chưa xác nhận và chưa lưu');
  refreshDirty();
});
$('useGradeSuggestionBtn').addEventListener('click', () => {
  if (!gradeChoice.suggestion || gradeChoice.pending) return;
  $('capBac').value = gradeChoice.suggestion;
  gradeChoice.manual = false;
  gradeChoice.retained = false;
  gradeChoice.confirmation = null;
  $('useGradeSuggestionBtn').hidden = true;
  showGradeState(suggestionLabel(gradeChoice.suggestion));
});
$('confirmGradeBtn').addEventListener('click', () => {
  if (!current || current.revoked_at || $('capBac').matches(':disabled')) return;
  if (!$('capBac').value) { showGradeState('REVIEW · Vui lòng chọn cấp bậc trước khi xác nhận.'); $('capBac').focus(); return; }
  if (!gradeChoice.manual && (gradeChoice.pending || (gradeChoice.retained && $('capBac').value !== gradeChoice.suggestion))) {
    showGradeState('Hãy dùng đề xuất hiện tại hoặc chọn lại cấp bậc thủ công trước khi xác nhận.');
    return;
  }
  clearTimeout(gradeTimer); ++gradeRevision;
  gradeChoice.confirmation = {cap_bac:$('capBac').value, confirm:gradeChoice.manual ? 'manual' : 'suggestion'};
  gradeChoice.title = $('chucVu').value.trim();
  showGradeState('Đã xác nhận lựa chọn — CHƯA LƯU. Nhấn Lưu & xác nhận để hoàn tất.');
  refreshDirty();
});
const PHASES = new Set(['EMPTY','IMAGE_SELECTED','CLASSIFYING','CLASSIFICATION_REVIEW','EXTRACTING','OCR_REVIEW','READY_TO_SAVE','SAVING','SAVED','ERROR']);
let workflow = {phase:'EMPTY', document_type:'UNKNOWN', classification_status:'PENDING', extraction_status:'NOT_STARTED', persistence_status:'UNSAVED', revocation_status:'ACTIVE', document_id:null};
let viewRevision = 0;
function transition(phase, dimensions = {}) {
  if (!PHASES.has(phase)) throw new Error('Invalid workflow phase');
  workflow = {...workflow,...dimensions,phase};
  $('workspace').dataset.workflowState = phase;
  $('workspace').dataset.documentId = workflow.document_id || '';
  $('workspace').dataset.documentType = workflow.document_type;
  $('workspace').dataset.classificationStatus = workflow.classification_status;
  $('workspace').dataset.extractionStatus = workflow.extraction_status;
  $('workspace').dataset.persistenceStatus = workflow.persistence_status;
  $('workflowState').textContent = {EMPTY:'Chờ tải ảnh',IMAGE_SELECTED:'Ảnh đã sẵn sàng',CLASSIFYING:'Đang đọc và phân loại…',CLASSIFICATION_REVIEW:'Cần xác nhận loại',EXTRACTING:'Đang xử lý kết quả',OCR_REVIEW:'Cần kiểm tra thông tin',READY_TO_SAVE:'Có thay đổi chưa lưu',SAVING:'Đang lưu thay đổi…',SAVED:'Hồ sơ đã được lưu',ERROR:'Thao tác chưa hoàn tất'}[phase];
  $('persistenceStatus').textContent = {UNSAVED:'Chưa có hồ sơ',PROCESSING:'Đang nhận diện và lưu…',SAVED:'Đã lưu tự động',DIRTY:'Có thay đổi chưa lưu',SAVING:'Đang lưu…'}[workflow.persistence_status] || 'Chưa có hồ sơ';
  const step = ['EMPTY','IMAGE_SELECTED','ERROR'].includes(phase) && !current ? 0 : ['CLASSIFYING','CLASSIFICATION_REVIEW'].includes(phase) ? 1 : 2;
  document.querySelectorAll('.workflow-steps li').forEach((item,index)=> { if (index===step) item.setAttribute('aria-current','step'); else item.removeAttribute('aria-current'); });
}

function normalizeRecord(record) {
  const valid = confirmedType(record);
  const employee = recordType(record) === 'NEW_EMPLOYEE';
  const normalized = {...record, document_type: valid || employee ? recordType(record) : 'UNKNOWN',
    persisted_status: record.status,
    classification_status: valid ? 'CONFIRMED' : 'REVIEW',
    extraction_status: valid ? record.extraction_status || record.ocr_status || record.status : 'NOT_RUN',
    status: valid ? record.status : 'REVIEW'};
  const keys = valid || employee ? fieldKeys(record) : [];
  for (const key of new Set([...KEYS, ...EMPLOYEE_FORM_KEYS, ...APPOINTMENT_KEYS, ...CONCURRENT_KEYS])) {
    if (employee && key === 'cap_bac') continue;
    if (keys.includes(key)) normalized[key] = record[key] ?? record.extracted_data?.[key] ?? null;
    else delete normalized[key];
  }
  if (!valid) normalized.extracted_data = {};
  return normalized;
}
let typeFilter = '';
let pageOffset = 0;
const PAGE_SIZE = 50;
const MAX_BATCH_FILES = 20;
const MAX_BYTES = 15 * 1024 * 1024;
const MAX_PIXELS = 20_000_000;
const IMAGE_TYPES = new Set(['image/png', 'image/jpeg', 'image/webp', 'image/bmp', 'image/x-ms-bmp', 'image/tiff']);
const IMAGE_EXTENSION = /\.(png|jpe?g|webp|bmp|tiff?)$/i;
const ui = Object.fromEntries([
  'notice', 'dropzone', 'fileInput', 'browseBtn', 'changeBtn', 'removeImageBtn', 'submitBtn', 'uploadCard',
  'uploadProgress', 'uploadEmpty', 'imagePreview', 'preview', 'previewSurface',
  'previewUnavailable', 'fileDetails', 'originalLink', 'enlargeBtn', 'previewDialog',
  'largePreview', 'previewCaption', 'resultTitle', 'resultStatus', 'articleText',
  'rawText', 'warnings', 'reviewForm', 'reviewFields', 'saveBtn', 'copyOneBtn',
  'dateError', 'ngayDieuChuyen', 'historyBody', 'historyTable', 'historyState',
  'search', 'count', 'copyAllBtn', 'refreshBtn', 'exportBtn', 'health',
  'stateFilter', 'revokeBtn', 'restoreBtn', 'lifecycleInfo', 'lifecycleHistory',
  'lifecycleEvents', 'documentImageLink', 'lifecycleDialog', 'lifecycleForm',
  'lifecycleTitle', 'lifecycleDescription', 'reasonLabel', 'revokeReason',
  'lifecycleError', 'cancelLifecycleBtn', 'confirmLifecycleBtn',
].map((id) => [id, $(id)]));
let selectedFile = null;
let appendFromPicker = false;
let pendingPastes = 0;
let pasteWork = Promise.resolve();
let batchItems = [];
let batchSequence = 0, batchRestoring = false, batchDb, persistenceFailed = false, previewingBatch = false;
const BATCH_SESSION = 'ocr-upload-batch-v1';
const BATCH_TTL = 24 * 60 * 60 * 1000;
const UPLOAD_TIMEOUT = 120_000;
let current = null;
let history = [];
let previewURL = null;
let uploading = false;
let saving = false;
let selecting = false;
let selectionVersion = 0;
let historyVersion = 0;
let historyController;
let debounce;
let dragDepth = 0;
let lastNotice = '';
let lifecycleBusy = false;
let deleteAllowed = false;
let pendingDelete = null;
let bulkLimit = 0;
let bulkTotal = 0;
let bulkPreviewBusy = false;
let matchingBatch = null;
const selectedRevoked = new Map();
const DELETE_PHRASE = 'XÓA VĨNH VIỄN';
const BATCH_ENDPOINT = '/api/permanent-deletions/batches';
const DELETE_HEADERS = {'Content-Type': 'application/json', 'X-OCR-Action': 'permanent-delete'};
const deleteDialog = $('permanentDeleteDialog');
const deleteForm = $('permanentDeleteForm');
const deleteInput = $('permanentDeletePhrase');
const deleteButton = $('confirmPermanentDelete');
const deleteCancel = $('cancelPermanentDelete');
const deleteError = $('permanentDeleteError');
let pendingLifecycle = null;
let historyReady = false;
let copying = false;
let formBaseline = '';  // form values as last saved, to know if "Save changes" is needed
const signing = {id:null, region:null, scale:1, x:0, y:0, drag:null, token:0, moved:false};
let reviewIds = [];
let reviewOnly = false;
let reviewQueueVersion = 0;
let advanceAfterSave = false;
const pendingURLs = new Set();

function notice(message, bad = false) {
  // A small text difference lets repeated messages be announced as well.
  const text = message === lastNotice ? message + '\u00a0' : message;
  lastNotice = text;
  ui.notice.classList.toggle('bad', bad);
  ui.notice.textContent = text;
}

function fmtDate(value) {
  if (!value) return '';
  const match = String(value).match(/^(\d{4})-(\d{2})-(\d{2})$/);
  return match ? `${match[3]}/${match[2]}/${match[1]}` : value;
}

function isoDate(value, label = 'Ngày điều chuyển') {
  const text = value.trim();
  if (!text) return '';
  const iso = text.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  const local = text.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
  if (!iso && !local) throw new Error(`${label} phải có dạng dd/mm/yyyy.`);
  const [year, month, day] = iso
    ? [+iso[1], +iso[2], +iso[3]]
    : [+local[3], +local[2], +local[1]];
  const date = new Date(0);
  date.setUTCFullYear(year, month - 1, day);
  date.setUTCHours(0, 0, 0, 0);
  if (year < 1 || date.getUTCFullYear() !== year || date.getUTCMonth() + 1 !== month || date.getUTCDate() !== day) {
    throw new Error(`${label} không hợp lệ.`);
  }
  return `${String(year).padStart(4, '0')}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
}

async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(typeof data.detail === 'string' ? data.detail : `Máy chủ trả lỗi HTTP ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return data;
}

function syncUploadState() {
  const waiting = batchItems.filter(item => item.state === 'QUEUED').length;
  const ready = waiting || (selectedFile && !current?.id);
  $('submitLabel').textContent = batchItems.length ? `Nhận diện tất cả ${waiting || batchItems.length} ảnh` : 'Nhận diện tài liệu';
  const queueBusy = uploading || saving || lifecycleBusy || batchRestoring || pendingPastes > 0;
  ui.submitBtn.disabled = !ready || selecting || queueBusy;
  ui.browseBtn.textContent = selectedFile || batchItems.length ? 'Thêm ảnh' : 'Chọn ảnh';
  ui.browseBtn.disabled = queueBusy;
  ui.changeBtn.disabled = uploading || pendingPastes > 0;
  ui.removeImageBtn.hidden = !selectedFile || Boolean(current?.id);
  ui.removeImageBtn.disabled = selecting || queueBusy;
  const locked = !current?.id || Boolean(current.revoked_at) || selecting || uploading || saving || lifecycleBusy;
  ui.reviewFields.disabled = locked || !confirmedType(current || {});
  // "Save changes" only when the form differs from what is stored; approving is
  // a separate action that is not needed once the record is verified.
  const dirty = !ui.reviewFields.disabled && formDirty();
  $('saveDraftBtn').disabled = !dirty;
  ui.saveBtn.disabled = ui.reviewFields.disabled || (!dirty && current?.persisted_status === 'VERIFIED');
  ui.saveBtn.textContent = dirty ? 'Lưu & xác nhận' : 'Xác nhận đã duyệt';
  ui.copyOneBtn.disabled = locked || copying || !exportable(current || {});
  syncReviewNav();
  $('classifyBtn').disabled = !current || locked || current.persisted_status === 'VERIFIED' || workflow.classification_status === 'CONFIRMED';
  $('manualType').disabled = $('classifyBtn').disabled;
  ui.revokeBtn.disabled = !current || uploading || saving || lifecycleBusy;
  ui.restoreBtn.disabled = !current || uploading || saving || lifecycleBusy;
  ui.copyAllBtn.disabled = !historyReady || uploading || saving || lifecycleBusy || copying || !TYPE_HEADERS.has(typeFilter) || !history.some(exportable);
  for (const button of $('batchItems').querySelectorAll('button')) button.disabled = queueBusy;
  $('clearBatch').disabled = queueBusy;
  for (const button of ui.historyBody.querySelectorAll('[data-lifecycle], [data-permanent-delete]')) button.disabled = uploading || saving || lifecycleBusy;
  syncBulkSelection();
  ui.uploadCard.setAttribute('aria-busy', String(selecting || uploading || pendingPastes > 0));
  ui.uploadProgress.hidden = !uploading && !batchItems.length;
}

function resetDocumentForImage() {
  viewRevision++;
  current = null;
  $('rereadBtn').hidden = true;
  $('supplementPanel').hidden = true;
  ui.reviewForm.reset();
  resetGrade({});
  ui.ngayDieuChuyen.name = 'ngay_dieu_chuyen';
  for (const id of ['dienThoai','congTrinhCu','congTrinhMoi']) { $(id).closest('label').hidden = false; $(id).disabled = false; }
  for (const label of ui.reviewForm.querySelectorAll('[data-concurrent-field],[data-employee-field]')) { label.hidden = true; label.querySelector('input,textarea').disabled = true; }
  $('chucVuLabel').textContent = 'CHỨC VỤ';
  $('congTrinhCuLabel').textContent = 'CÔNG TRÌNH HIỆN TẠI';
  clearDateError();
  ui.articleText.textContent = ''; ui.rawText.textContent = '';
  ui.warnings.hidden = true; ui.warnings.textContent = '';
  $('infoBoxBtn').hidden = true; $('fieldReviewInfo').hidden = true;
  showSigning(null);
  ui.lifecycleEvents.replaceChildren(); ui.lifecycleHistory.hidden = true;
  ui.lifecycleInfo.textContent = '';
  ui.documentImageLink.hidden = true; ui.documentImageLink.removeAttribute('href');
  ui.revokeBtn.hidden = true; ui.restoreBtn.hidden = true;
  $('resultContent').hidden = true; $('resultEmpty').hidden = false;
  $('resultEmpty').textContent = 'Kết quả sẽ xuất hiện sau khi nhận diện và xác định loại tài liệu.';
  $('classifyForm').hidden = true; $('manualType').value = '';
  $('documentTypeLabel').textContent = 'Ảnh đang chờ nhận diện';
  $('classificationStatus').textContent = 'Chưa phân loại'; $('classificationStatus').className = 'status neutral';
  $('classificationInfo').textContent = 'Nhấn Nhận diện tài liệu để hệ thống xác định loại ảnh.';
  ui.resultStatus.textContent = 'Chưa nhận diện'; ui.resultStatus.className = 'status neutral';
  workflow = {phase:'IMAGE_SELECTED',document_type:'UNKNOWN',classification_status:'PENDING',extraction_status:'NOT_STARTED',persistence_status:'UNSAVED',revocation_status:'ACTIVE',document_id:null};
  transition('IMAGE_SELECTED');
}

function clearPendingImage() {
  selectionVersion++;
  selectedFile = null;
  if (ui.previewDialog.open) ui.previewDialog.close();
  ui.preview.removeAttribute('src'); ui.largePreview.removeAttribute('src');
  if (previewURL) URL.revokeObjectURL(previewURL);
  previewURL = null;
  ui.fileDetails.textContent = ''; ui.originalLink.removeAttribute('href');
  ui.imagePreview.hidden = true; ui.uploadEmpty.hidden = false;
}

function supportedFile(file) {
  const type = file.type.toLowerCase();
  return IMAGE_TYPES.has(type) ||
    ((!type || type === 'application/octet-stream') && IMAGE_EXTENSION.test(file.name));
}

function imageSize(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve({ width: image.naturalWidth, height: image.naturalHeight });
    image.onerror = () => reject(new Error('Không đọc được ảnh. Tệp có thể bị hỏng hoặc có định dạng không hỗ trợ.'));
    image.src = url;
  });
}

async function pickFile(file) {
  if (!file) return;
  if (uploading || saving || lifecycleBusy) {
    notice('Đang nhận diện ảnh hiện tại. Vui lòng chờ trước khi đổi ảnh.', true);
    return;
  }
  // Invalidate any earlier decode, even when this selection is invalid.
  const version = ++selectionVersion;
  selecting = false;
  syncUploadState();
  if (!supportedFile(file)) {
    notice('Chỉ hỗ trợ ảnh PNG, JPG, WEBP, BMP và TIFF.', true);
    return;
  }
  if (!file.size || file.size > MAX_BYTES) {
    notice('Ảnh rỗng hoặc vượt quá 15 MB.', true);
    return;
  }
  selecting = true;
  syncUploadState();
  const url = URL.createObjectURL(file);
  pendingURLs.add(url);
  try {
    let size;
    try {
      size = await imageSize(url);
    } catch (error) {
      // Edge/Chrome do not decode TIFF; keep the backend-supported upload available.
      if (file.type !== 'image/tiff' && !/\.tiff?$/i.test(file.name)) throw error;
    }
    if (version !== selectionVersion) return;
    if (size && (!size.width || !size.height || size.width * size.height > MAX_PIXELS)) {
      throw new Error('Ảnh vượt quá giới hạn 20 triệu pixel.');
    }
    resetDocumentForImage();
    if (ui.previewDialog.open) ui.previewDialog.close();
    ui.largePreview.removeAttribute('src');
    ui.preview.removeAttribute('src');
    if (previewURL) URL.revokeObjectURL(previewURL);
    selectedFile = file;
    previewURL = url;
    pendingURLs.delete(url);
    ui.previewSurface.hidden = !size;
    ui.previewUnavailable.hidden = Boolean(size);
    ui.enlargeBtn.disabled = !size;
    if (size) {
      ui.preview.width = size.width;
      ui.preview.height = size.height;
      ui.preview.src = url;
      ui.largePreview.width = size.width;
      ui.largePreview.height = size.height;
    }
    ui.originalLink.href = url;
    const dimensions = size ? ` · ${size.width} × ${size.height} px` : '';
    ui.fileDetails.textContent = `${file.name || 'Ảnh clipboard'} · ${file.type || 'Ảnh theo phần mở rộng'} · ${(file.size / 1024).toFixed(0)} KB${dimensions}`;
    ui.uploadEmpty.hidden = true;
    ui.imagePreview.hidden = false;
    notice(size ? 'Đã chọn ảnh. Bạn có thể phóng to để kiểm tra trước khi nhận diện.' : 'Đã chọn TIFF. Máy chủ sẽ kiểm tra ảnh khi nhận diện; trình duyệt không hỗ trợ xem trước.');
  } catch (error) {
    if (version === selectionVersion) notice(error.message, true);
  } finally {
    if (pendingURLs.delete(url)) URL.revokeObjectURL(url);
    if (version === selectionVersion) {
      selecting = false;
      syncUploadState();
    }
  }
}

// Results are saved by the server as soon as OCR finishes; labels say so.
const BATCH_LABELS = {QUEUED:'Chờ nhận diện', PROCESSING:'Đang nhận diện', SUCCESS:'Đã nhận diện và lưu tự động',
  REVIEW:'Đã lưu — cần kiểm tra', FAILED:'Lỗi — chưa lưu', DUPLICATE:'Ảnh đã tồn tại — mở hồ sơ hiện có'};
const fileSizeFormat = new Intl.NumberFormat('vi-VN', {maximumFractionDigits:1});

function queuedItem(file, key) {
  const detail = !supportedFile(file) ? 'Định dạng ảnh không được hỗ trợ.'
    : !file.size || file.size > MAX_BYTES ? 'Ảnh rỗng hoặc vượt quá 15 MB.' : '';
  return {key, name:file.name || 'Ảnh clipboard', size:file.size, file:detail ? null : file,
    state:detail ? 'FAILED' : 'QUEUED', detail};
}

function addFilesToQueue(files, {append = false, fromPaste = false} = {}) {
  if (!batchItems.length && files.length && (append || files.length > 1) && selectedFile && !current?.id) {
    files = [selectedFile, ...files];
  }
  const count = batchItems.length + files.length;
  if (!files.length || count > MAX_BATCH_FILES) {
    notice(files.length ? `Mỗi lượt tối đa ${MAX_BATCH_FILES} ảnh. Hãy chia nhỏ danh sách.` : 'Không tìm thấy tệp ảnh. Hãy thả tệp từ máy hoặc dán ảnh chụp.', true);
    return false;
  }
  if (uploading || saving || lifecycleBusy || batchRestoring || (pendingPastes && !fromPaste)) {
    notice('Đang xử lý tài liệu. Vui lòng chờ trước khi đổi ảnh.', true);
    return false;
  }
  if (files.length === 1 && !batchItems.length && !fromPaste) {
    void pickFile(files[0]);
    return true;
  }
  clearPendingImage();
  selecting = false;
  if (!batchItems.length) resetDocumentForImage();
  for (const file of files) {
    const item = queuedItem(file, ++batchSequence);
    batchItems.push(item);
    void persistBatchItem(item);
  }
  renderBatch();
  syncUploadState();
  void buildBatchThumbnails();
  if (!fromPaste) notice(`Đã chọn ${count} tệp. Nhấn Nhận diện tất cả để xử lý danh sách.`);
  return true;
}

async function equalImageBytes(left, right) {
  if (left.size !== right.size) return false;
  // Compare bounded chunks so this works on HTTP and with large queued files.
  const chunk = 128 * 1024;
  for (let offset = 0; offset < left.size; offset += chunk) {
    const [a, b] = await Promise.all([left, right].map(async blob =>
      new Uint8Array(await blob.slice(offset, offset + chunk).arrayBuffer())));
    if (!a.every((byte, index) => byte === b[index])) return false;
  }
  return true;
}

async function alreadyInQueue(file, pending) {
  for (const original of pending) {
    if (await equalImageBytes(file, original)) return true;
  }
  for (const item of batchItems) {
    let original = item.file;
    if (!original && item.id && item.size === file.size) {
      // Successful uploads release the local File. Only check candidates of the same size.
      try {
        const response = await fetch('/api/documents/' + encodeURIComponent(item.id) + '/image',
          {signal:AbortSignal.timeout(2500)});
        if (response.ok) original = await response.blob();
      } catch { /* Server-side SHA-256 still detects a duplicate at upload. */ }
    }
    if (original && await equalImageBytes(file, original)) return true;
  }
  return false;
}

async function appendClipboardImages(files, unsupported) {
  const preview = selectedFile && !current?.id ? selectedFile : null;
  const available = MAX_BATCH_FILES - batchItems.length - Number(Boolean(preview));
  if (available <= 0) {
    notice(`Mỗi lượt tối đa ${MAX_BATCH_FILES} ảnh. Hãy bỏ bớt ảnh hoặc bắt đầu lượt mới.`, true);
    return;
  }
  const added = [];
  let invalid = unsupported, duplicates = 0;
  for (const file of files) {
    if (!file.size || file.size > MAX_BYTES) {
      invalid++;
      continue;
    }
    if (await alreadyInQueue(file, preview ? [preview, ...added] : added)) {
      duplicates++;
      continue;
    }
    const url = URL.createObjectURL(file);
    try {
      const {width, height} = await imageSize(url);
      if (!width || !height || width * height > MAX_PIXELS) {
        invalid++;
        continue;
      }
    } catch {
      invalid++;
      continue;
    } finally {
      URL.revokeObjectURL(url);
    }
    const sequence = batchSequence + added.length + 1 + Number(Boolean(preview));
    const extension = file.type === 'image/x-ms-bmp' ? 'bmp' : file.type.split('/')[1];
    const displayFile = !file.name || file.name === 'image.png'
      ? new File([file], 'anh-clipboard-' + sequence + '.' + extension, {type:file.type}) : file;
    added.push(displayFile);
    if (added.length > available) {
      notice(`Mỗi lượt tối đa ${MAX_BATCH_FILES} ảnh. Danh sách hiện tại được giữ nguyên.`, true);
      return;
    }
  }
  if (added.length && !addFilesToQueue(added, {append:true, fromPaste:true})) return;
  const messages = [];
  if (added.length) messages.push(`Đã thêm ${added.length} ảnh. Tổng cộng ${batchItems.length} ảnh.`);
  if (duplicates) messages.push(`Bỏ qua ${duplicates} ảnh trùng.`);
  if (invalid) messages.push(`Bỏ qua ${invalid} tệp ảnh không hợp lệ.`);
  notice(messages.join(' '), invalid > 0);
}

function batchStore(mode, action) {
  batchDb ??= new Promise((resolve, reject) => {
    const open = indexedDB.open('ocr-workspace-upload', 1);
    open.onupgradeneeded = () => {
      const items = open.result.createObjectStore('items', {keyPath:['tab','key']});
      items.createIndex('tab','tab');
      items.createIndex('expires','expires');
    };
    open.onsuccess = () => resolve(open.result);
    open.onerror = () => reject(open.error);
    open.onblocked = () => reject(new Error('Không thể mở hàng đợi cục bộ.'));
  });
  return batchDb.then(db => new Promise((resolve, reject) => {
    const tx = db.transaction('items', mode);
    const request = action(tx.objectStore('items'));
    tx.oncomplete = () => resolve(request?.result);
    tx.onabort = () => reject(tx.error);
  }));
}

function batchStorageUnavailable() {
  persistenceFailed = true;
  $('batchRecovery').textContent = 'Trình duyệt không lưu được hàng đợi. Hãy giữ tab này mở để tiếp tục.';
  $('batchRecovery').hidden = false;
}

async function persistBatchItem(item) {
  if (persistenceFailed) return;
  try {
    let tab = sessionStorage.getItem(BATCH_SESSION);
    if (!tab) {
      tab = Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
      sessionStorage.setItem(BATCH_SESSION, tab);
    }
    // Save only the changed row. Release the File after the server has saved it.
    const {thumbnailURL, ...data} = item;
    await batchStore('readwrite', store => store.put({...data, tab, expires:Date.now()+BATCH_TTL}));
  } catch { batchStorageUnavailable(); }
}

async function removeBatchItem(item) {
  batchItems = batchItems.filter(entry => entry !== item);
  if (item.thumbnailURL) URL.revokeObjectURL(item.thumbnailURL);
  renderBatch();
  syncUploadState();
  try {
    const tab = sessionStorage.getItem(BATCH_SESSION);
    if (tab && !persistenceFailed) await batchStore('readwrite', store => store.delete([tab,item.key]));
  } catch { batchStorageUnavailable(); }
}

async function restoreBatch() {
  try {
    const tab = sessionStorage.getItem(BATCH_SESSION);
    batchRestoring = Boolean(tab);
    if (batchRestoring) syncUploadState();
    await batchStore('readwrite', store => {
      const cursor = store.index('expires').openKeyCursor(IDBKeyRange.upperBound(Date.now()));
      cursor.onsuccess = () => {
        if (!cursor.result) return;
        store.delete(cursor.result.primaryKey);
        cursor.result.continue();
      };
    });
    if (!tab) return;
    batchItems = await batchStore('readonly', store => store.index('tab').getAll(tab));
    if (!batchItems.length) return;
    batchSequence = Math.max(...batchItems.map(item => item.key));
    for (const item of batchItems) {
      if (item.thumbnail) item.thumbnailURL = URL.createObjectURL(item.thumbnail);
      else item.previewAttempted = false;
    }
    renderBatch();
    syncUploadState();
    void buildBatchThumbnails();
    const currentRecords=new Map();
    for (const item of batchItems.filter(item=>item.id)) {
      if (!currentRecords.has(item.id)) {
        const fresh=await request('/api/documents/'+encodeURIComponent(item.id),{signal:AbortSignal.timeout(2500)})
          .catch(error=>({deleted:error.status===404}));
        currentRecords.set(item.id,fresh);
      }
      const {document,deleted}=currentRecords.get(item.id);
      if (document?.id===item.id) showBatchResult(item,document);
      if (deleted) {
        item.id=null;
        item.result=null;
        item.state='FAILED';
        item.detail='Hồ sơ không còn trong lịch sử.';
      }
      void persistBatchItem(item);
    }
    for (const item of batchItems.filter(item=>item.state==='PROCESSING')) await recoverInterruptedItem(item);
    renderBatch();
    $('batchRecovery').textContent = 'Đã khôi phục danh sách. Nhấn Nhận diện tất cả để chạy các ảnh còn chờ.';
    $('batchRecovery').hidden = false;
  } catch { batchStorageUnavailable(); }
  finally {
    batchRestoring = false;
    syncUploadState();
  }
}

function buildBatchThumbnails() {
  if (previewingBatch) return previewingBatch;
  previewingBatch = (async () => {
    for (const item of batchItems) {
      if (!item.file || item.thumbnail || item.previewAttempted) continue;
      item.previewAttempted = true;
      try {
        const bitmap = await createImageBitmap(item.file, {resizeWidth:96,resizeHeight:96,resizeQuality:'low'});
        const canvas = document.createElement('canvas');
        canvas.width = bitmap.width;
        canvas.height = bitmap.height;
        try { canvas.getContext('2d').drawImage(bitmap,0,0); }
        finally { bitmap.close(); }
        const thumbnail = await new Promise(resolve => canvas.toBlob(resolve,'image/webp',.75));
        if (thumbnail && batchItems.includes(item)) {
          item.thumbnail = thumbnail;
          item.thumbnailURL = URL.createObjectURL(thumbnail);
          const image = $('batchItems').querySelector(`[data-batch-key="${item.key}"] img`);
          if (image) { image.src = item.thumbnailURL; image.hidden = false; }
          await persistBatchItem(item);
        }
      } catch { /* A failed preview does not reject a server-supported image. */ }
    }
  })().finally(() => { previewingBatch = false; });
  return previewingBatch;
}

function batchResultsSummary() {
  const counts = Object.fromEntries(Object.keys(BATCH_LABELS).map(state => [state,0]));
  for (const item of batchItems) counts[item.state]++;
  return {completed:batchItems.length-counts.QUEUED-counts.PROCESSING,counts};
}

function renderBatch() {
  const list = $('batchItems');
  $('batchPanel').hidden = !batchItems.length;
  const {completed,counts} = batchResultsSummary();
  const progress = $('ocrProgress');
  progress.max = batchItems.length || 1;
  progress.value = completed;
  $('ocrProgressLabel').textContent = `Đã xử lý ${completed}/${batchItems.length} tệp`;
  $('batchSummary').textContent = `Tổng ${batchItems.length} · Đã xử lý ${completed} · Thành công ${counts.SUCCESS} · Cần kiểm tra ${counts.REVIEW} · Thất bại ${counts.FAILED} · Trùng ${counts.DUPLICATE}`;
  $('expandBatch').hidden = !batchItems.some(item => item.result);
  const expanded = new Set([...list.querySelectorAll('details[open]')].map(node=>node.closest('li').dataset.batchKey));
  list.replaceChildren(...batchItems.map(item => {
    const row = el('li', '', {'data-batch-key':item.key});
    const picture = el('img','',{alt:'',width:48,height:48,decoding:'async'});
    picture.hidden = !item.thumbnailURL;
    if (item.thumbnailURL) picture.src = item.thumbnailURL;
    const description = el('div', '', {class:'batch-description'});
    const stages={UPLOADED:'Đã tải lên máy chủ, chờ OCR',QUEUED:'Đang chờ lượt OCR trên máy chủ',PROCESSING:'Máy chủ đang OCR',SAVED:'Máy chủ đã lưu hồ sơ'};
    const label=item.state==='PROCESSING' ? stages[item.serverStage] || 'Đang gửi ảnh' : BATCH_LABELS[item.state];
    description.append(el('strong',item.name),el('span',label,{'data-batch-state':item.state}));
    const size = item.size ?? item.file?.size;
    if (size !== undefined) {
      const label = size < 1024 ? size + ' B' : fileSizeFormat.format(size / 1024) + ' KB';
      description.append(el('small',label,{class:'batch-size'}));
    }
    if (item.duration !== undefined) description.append(el('small',`${(item.duration/1000).toFixed(1)} giây`));
    if (item.detail) description.append(el('p',item.detail,{class:'field-hint'}));
    if (item.result) {
      const data=item.result;
      description.append(el('p',[TYPE_NAMES[data.type],data.name,data.field].filter(Boolean).join(' · ')));
      const details=el('details');
      details.open=expanded.has(String(item.key));
      details.append(el('summary','Xem kết quả'),el('p',data.savedStatus,{class:'field-hint'}));
      if (data.warnings.length) {
        const warnings=el('ul');
        warnings.append(...data.warnings.map(warning=>el('li',warning)));
        details.append(warnings);
      }
      description.append(details);
    }
    const actions=el('div','',{class:'result-actions'});
    const button=(label,operation)=>el('button',label,{type:'button',class:'btn outline',
      'data-batch-op':operation,'aria-label':`${label} ${item.name}`});
    if (item.id) {
      actions.append(button('Mở hồ sơ','open'));
      if (!item.result.revoked) actions.append(button(item.result.type==='UNKNOWN' ? 'Xác nhận loại' : 'Chỉnh sửa','edit'));
      if (item.result.ocrFailed && item.file) actions.append(button('Thử lại OCR','retry'));
    } else if (item.state === 'FAILED') {
      if (item.file) actions.append(button('Thử lại','retry'));
      actions.append(button('Chọn lại ảnh','replace'));
    }
    if (item.state==='QUEUED' || item.state==='FAILED') actions.append(button('Bỏ ảnh','remove'));
    row.append(picture,description,actions);
    return row;
  }));
}

function uploadForm(file) {
  const form = new FormData();
  form.append('file', file, file.name || 'clipboard.png');
  return form;
}

async function postImage(file, uploadId) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), UPLOAD_TIMEOUT);
  try {
    return await request('/api/documents', {method:'POST', body:uploadForm(file), signal:controller.signal,
      headers:uploadId ? {'X-OCR-Upload-Id':uploadId} : undefined});
  } catch (error) {
    if (controller.signal.aborted) throw new Error('Hết thời gian chờ. Có thể thử lại ảnh này.');
    throw error;
  } finally { clearTimeout(timer); }
}

async function readReceipt(item) {
  if (!item.uploadId) return {};
  return request('/api/uploads/' + encodeURIComponent(item.uploadId), {signal:AbortSignal.timeout(2500)});
}

function updateServerStage(item, receipt) {
  if (item.state==='PROCESSING' && receipt.stage !== item.serverStage &&
      ['UPLOADED','QUEUED','PROCESSING','SAVED'].includes(receipt.stage)) {
    item.serverStage=receipt.stage;
    renderBatch();
    syncUploadState();
  }
}

async function recoverInterruptedItem(item) {
  const deadline=performance.now()+UPLOAD_TIMEOUT;
  try {
    let receipt=await readReceipt(item);
    while (['UPLOADED','QUEUED','PROCESSING'].includes(receipt.stage) && performance.now()<deadline) {
      updateServerStage(item,receipt);
      await new Promise(resolve=>setTimeout(resolve,1200));
      receipt=await readReceipt(item);
    }
    let documentId=receipt.document_id;
    if (!documentId && item.file) {
      const match=await request('/api/uploads/lookup',{method:'POST',body:uploadForm(item.file),
        signal:AbortSignal.timeout(8000)});
      documentId=match.document_id;
    }
    if (documentId) {
      const {document}=await request('/api/documents/' + encodeURIComponent(documentId),{signal:AbortSignal.timeout(8000)});
      if (document?.id===documentId) {
        item.state=receipt.duplicate ? 'DUPLICATE' : 'SUCCESS';
        showBatchResult(item,document);
        item.detail='Đã khôi phục hồ sơ từ PostgreSQL.';
        item.file=null;
      }
    }
  } catch { /* The original File remains available if the server is unreachable. */ }
  if (item.state==='PROCESSING') {
    item.state=item.file ? 'QUEUED' : 'FAILED';
    item.detail='Lượt trước bị gián đoạn. Có thể tiếp tục với ảnh đang chờ.';
  }
  await persistBatchItem(item);
}

function showBatchResult(item, document) {
  const type = recordType(document);
  const missing = document.review_required || !confirmedType(document) || document.status === 'REVIEW' || document.ocr_failed;
  if (item.state !== 'DUPLICATE') item.state = missing ? 'REVIEW' : 'SUCCESS';
  item.id = document.id;
  item.result = {type, name:document.ho_ten,
    field:document.chuc_vu_moi || document.cong_trinh_dieu_chuyen || document.chuc_vu || '',
    warnings:document.warnings || [], revoked:Boolean(document.revoked_at),
    ocrFailed:Boolean(document.ocr_failed),
    savedStatus:document.revoked_at ? 'Đã thu hồi'
      : document.ocr_failed ? 'Đã lưu ảnh, nhận diện thất bại — có thể thử lại.'
      : document.status === 'VERIFIED' ? 'Đã lưu tự động · Đã xác nhận'
      : missing ? 'Đã lưu — cần kiểm tra thông tin.' : 'Đã nhận diện và lưu tự động.'};
}

async function processBatch(items) {
  if (uploading || saving || lifecycleBusy || !items.length) return;
  uploading = true;
  syncUploadState();
  try {
    await buildBatchThumbnails();
    for (const item of items) {
      item.state = 'PROCESSING';
      item.detail = '';
      item.serverStage = null;
      item.uploadId = Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
      renderBatch();
      syncUploadState();
      await persistBatchItem(item);
      const started = performance.now();
      const poll=setInterval(()=>{ void readReceipt(item).then(receipt=>updateServerStage(item,receipt)).catch(()=>{}); },1500);
      try {
        const {document,duplicate,reclassified} = await postImage(item.file,item.uploadId);
        if (!document?.id) throw new Error('Máy chủ chưa trả về hồ sơ. Có thể thử lại ảnh này.');
        item.state = duplicate && !reclassified ? 'DUPLICATE' : 'SUCCESS';
        showBatchResult(item,document);
        if (document.ocr_failed) item.detail = 'Đã lưu ảnh, nhận diện thất bại — có thể thử lại.';
        else if (reclassified) item.detail = `Ảnh đã có: đã đọc lại cùng hồ sơ và phân loại ${TYPE_NAMES[recordType(document)]}.`;
        else if (duplicate) item.detail = reclassified === false ? 'Ảnh đã có, đã đọc lại nhưng chưa đủ bằng chứng. Xác nhận loại ở bước 02.'
          : 'Ảnh đã tồn tại — mở hồ sơ hiện có. OCR không chạy lại.';
        if (!document.ocr_failed) item.file = null;  // keep the file so a failed OCR can be retried
      } catch (error) {
        item.state = 'FAILED';
        item.detail = error.message;
      } finally {
        clearInterval(poll);
        item.duration = performance.now()-started;
        await persistBatchItem(item);
        renderBatch();
        syncUploadState();
      }
    }
    const {completed,counts} = batchResultsSummary();
    notice(`Đã xử lý ${completed} tệp. Mở được ${counts.SUCCESS+counts.REVIEW+counts.DUPLICATE} hồ sơ, ${counts.FAILED} tệp lỗi.`
      + ` Đã lưu tự động ${counts.SUCCESS+counts.REVIEW} hồ sơ mới; không cần bấm Lưu.`, counts.FAILED>0);
    await loadHistory();
  } finally {
    uploading = false;
    syncUploadState();
  }
}

ui.browseBtn.addEventListener('click', () => {
  appendFromPicker = true;
  ui.fileInput.click();
});
ui.changeBtn.addEventListener('click', () => {
  appendFromPicker = false;
  ui.fileInput.click();
});
ui.removeImageBtn.addEventListener('click', () => {
  clearPendingImage();
  resetDocumentForImage();
  transition('EMPTY');
  syncUploadState();
  notice('Đã bỏ ảnh đang chọn.');
  ui.browseBtn.focus();
});
ui.fileInput.addEventListener('cancel', () => { appendFromPicker = false; });
ui.fileInput.addEventListener('change', () => {
  const files = Array.from(ui.fileInput.files);
  const append = appendFromPicker;
  appendFromPicker = false;
  ui.fileInput.value = ''; // Allow choosing the same file again after a failure.
  if (files.length) addFilesToQueue(files, {append});
});

function isFileDrag(event) {
  return Array.from(event.dataTransfer?.types || []).includes('Files');
}
function resetDrag() {
  dragDepth = 0;
  ui.dropzone.classList.remove('dragover');
}
ui.dropzone.addEventListener('dragenter', (event) => {
  if (!isFileDrag(event)) return;
  event.preventDefault();
  dragDepth++;
  if (!uploading) ui.dropzone.classList.add('dragover');
});
ui.dropzone.addEventListener('dragover', (event) => {
  if (!isFileDrag(event)) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = uploading ? 'none' : 'copy';
});
ui.dropzone.addEventListener('dragleave', () => {
  dragDepth = Math.max(0, dragDepth - 1);
  if (!dragDepth) resetDrag();
});
ui.dropzone.addEventListener('drop', (event) => {
  event.preventDefault();
  resetDrag();
  addFilesToQueue(Array.from(event.dataTransfer?.files || []));
});
// Prevent an accidental file drop outside the target from replacing the app.
document.addEventListener('dragover', (event) => {
  if (isFileDrag(event)) event.preventDefault();
});
document.addEventListener('drop', (event) => {
  resetDrag();
  if (!isFileDrag(event)) return;
  event.preventDefault();
  if (!ui.dropzone.contains(event.target)) notice('Hãy thả ảnh vào vùng Nguồn Quyết định.', true);
});
document.addEventListener('dragend', resetDrag);
window.addEventListener('blur', resetDrag);

document.addEventListener('paste', (event) => {
  if (event.defaultPrevented || document.querySelector('dialog[open]')) return;
  const target = event.target;
  if (target instanceof Element &&
      (target.closest('input, textarea, select, [role="textbox"]') || target.isContentEditable)) return;
  const clipboard = event.clipboardData;
  if (!clipboard) return;
  // Read synchronously during paste; clipboard items are not available after an await.
  const files = Array.from(clipboard.files || []);
  const items = Array.from(clipboard.items || []).filter(item => item.kind === 'file');
  if (!files.length) files.push(...items.map(item => item.getAsFile()).filter(Boolean));
  if (!files.length) {
    if (items.length) notice('Clipboard chưa cung cấp được ảnh. Hãy chụp/copy lại ảnh hoặc chọn tệp từ máy.', true);
    return; // Ordinary text paste keeps its native behavior.
  }
  const images = files.filter(file => IMAGE_TYPES.has(file.type.toLowerCase()));
  if (!images.length) {
    notice('Clipboard không có ảnh được hỗ trợ. Hãy dùng Thêm ảnh hoặc kéo thả.', true);
    return;
  }
  if (uploading || saving || lifecycleBusy || batchRestoring || selecting) {
    notice('Đang xử lý ảnh. Hãy thử dán lại sau khi thao tác hiện tại hoàn tất.', true);
    return;
  }
  event.preventDefault();
  pendingPastes++;
  syncUploadState();
  pasteWork = pasteWork.then(() => appendClipboardImages(images, files.length - images.length))
    .catch(() => notice('Không đọc được ảnh clipboard. Hãy copy lại ảnh hoặc chọn từ máy.', true))
    .finally(() => {
      pendingPastes--;
      syncUploadState();
    });
});

ui.enlargeBtn.addEventListener('click', () => {
  if (!previewURL || ui.enlargeBtn.disabled) return;
  ui.largePreview.src = previewURL;
  ui.previewCaption.textContent = ui.fileDetails.textContent;
  setZoom(0);
  ui.previewDialog.showModal();
});
let informationBoxURL;
ui.previewDialog.addEventListener('close', () => {
  ui.largePreview.removeAttribute('src');
  if (informationBoxURL) URL.revokeObjectURL(informationBoxURL);
  informationBoxURL = null;
});

function scrollToResult() {
  ui.resultTitle.focus();
  ui.resultTitle.scrollIntoView({
    behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
    block: 'start',
  });
}

function clearDateError() {
  for (const input of [ui.ngayDieuChuyen, $('ngayKy'), $('ngaySinh'), $('ngayBatDau')]) input.removeAttribute('aria-invalid');
  ui.dateError.textContent = '';
  ui.dateError.hidden = true;
}
for (const input of [ui.ngayDieuChuyen, $('ngayKy'), $('ngaySinh'), $('ngayBatDau')]) input.addEventListener('input', clearDateError);

function renderDocument(payload, {focus = true} = {}) {
  const document = normalizeRecord(payload);
  current = document;
  const matches = batchItems.filter(item => item.id === document.id);
  for (const item of matches) { showBatchResult(item,document); void persistBatchItem(item); }
  if (matches.length) renderBatch();
  ui.reviewForm.reset();
  const known = confirmedType(document);
  const persisted = Boolean(document.id);
  transition(known ? 'EXTRACTING' : 'CLASSIFICATION_REVIEW', {document_type:recordType(document),classification_status:document.classification_status,extraction_status:document.extraction_status,persistence_status:persisted?'SAVED':'UNSAVED',revocation_status:document.revoked_at?'REVOKED':'ACTIVE',document_id:document.id||null});
  const employee = recordType(document) === 'NEW_EMPLOYEE';
  const appointment = recordType(document) === 'APPOINTMENT_DECISION';
  const concurrent = recordType(document) === 'CONCURRENT_APPOINTMENT_DECISION';
  $('resultCard').classList.toggle('employee-result', employee);
  $('gradePanel').hidden = !employee && !appointment;
  $('capBac').disabled = !employee && !appointment;
  $('confirmGradeBtn').hidden = !employee;
  resetGrade(employee ? document : {});
  if (appointment) {
    showGradeState(document.cap_bac ? 'Cấp bậc ghi trên Quyết định' : 'Chưa đọc được cấp bậc');
    $('gradeHint').textContent = 'Đối chiếu cấp bậc trong Điều 1 trước khi lưu.';
  }
  showSigning(appointment && persisted ? document : null);
  const panel = $('employeeImagePanel');
  panel.hidden = !employee;
  if (employee && persisted) $('employeeImage').src = `/api/documents/${encodeURIComponent(document.id)}/image`;
  else $('employeeImage').removeAttribute('src');
  $('infoBoxBtn').hidden = !employee || !document.information_box_url;
  $('rereadBtn').hidden = !(employee && persisted && known && !document.revoked_at);
  renderSupplements(document);
  const fieldReview=document.employee_information?.field_review || {};
  const labels={ho_ten:'Họ tên',chuc_vu:'Chức vụ',ngay_gia_nhap:'Ngày gia nhập',ngay_sinh:'Ngày sinh',chuyen_nganh:'Chuyên ngành',
    kinh_nghiem:'Kinh nghiệm',cong_trinh_hien_tai:'Công tác tại',ngay_bat_dau_cong_tac:'Ngày bắt đầu công tác',so_dien_thoai:'Số điện thoại'};
  const uncertain=Object.keys(labels).filter(key=>fieldReview[key]).map(key=>labels[key]);
  // Given names written in the poster text: a pointer for the reviewer, never filled in.
  const mentions=(document.employee_information?.name_mentions || []).filter(Boolean);
  const mentionHint=employee && fieldReview.ho_ten && mentions.length
    ? ' Nội dung poster nhắc tên gọi: '+mentions.map(name=>'“'+name+'”').join(', ')+' — chỉ là tên gọi, nhập đủ họ tên theo ảnh gốc.' : '';
  $('fieldReviewInfo').hidden = !employee || !uncertain.length;
  $('fieldReviewInfo').textContent = uncertain.length ? 'Cần đối chiếu ảnh: '+uncertain.join(', ')+'.'+mentionHint : '';
  $('documentTypeLabel').textContent = TYPE_NAMES[recordType(document)] || 'Chưa xác định';
  $('classificationStatus').textContent = known ? 'Đã xác định' : 'Cần xác nhận';
  $('classificationStatus').className = 'status ' + (known ? 'success' : 'review');
  $('typeIcon').textContent = employee ? '♧' : known ? '▤' : '◇';
  $('classifyForm').hidden = known || !persisted || Boolean(document.revoked_at) || document.persisted_status === 'VERIFIED';
  const evidence = (document.classification?.evidence || []).map((code) => CLASSIFICATION_EVIDENCE[code]).filter(Boolean);
  $('classificationInfo').textContent = known ? 'Hệ thống đã xác định loại tài liệu. Kiểm tra thông tin ở bước 03.' + (evidence.length ? ' Bằng chứng: ' + evidence.join('; ') + '.' : '') : document.revoked_at ? 'Hồ sơ đã thu hồi. Khôi phục trước khi xác nhận loại.' : document.persisted_status === 'VERIFIED' ? 'Hồ sơ đã xác minh nhưng thiếu loại hợp lệ. Cần đối chiếu dữ liệu đã lưu; không tự phân loại lại.' : 'Chưa đủ bằng chứng xác định loại. Xem ảnh gốc và chọn loại tài liệu để tiếp tục.';
  $('manualType').value = recordType(document) === 'UNKNOWN' ? '' : recordType(document);
  $('resultContent').hidden = false;
  $('resultContent').querySelector('.result-columns').hidden = !known && !employee;
  $('resultEmpty').hidden = known || employee;
  $('resultEmpty').textContent = 'Cần xác nhận loại tài liệu tại bước 02 trước khi hiển thị các trường thông tin.';
  $('fieldsTitle').textContent = employee ? 'Thông tin nhân viên mới' : appointment ? 'Thông tin bổ nhiệm' : concurrent ? 'Thông tin kiêm nhiệm' : 'Thông tin điều chuyển';
  $('articleTitle').textContent = employee ? 'Văn bản nguồn đối chiếu' : 'Nội dung Điều 1';
  ui.articleText.textContent = employee ? (document.raw_text || 'Chưa đọc đủ 3 trường. Kiểm tra ảnh gốc.') : document.article1_text || 'Không đọc được Điều 1. Kiểm tra ảnh và văn bản OCR.';
  ui.rawText.textContent = document.raw_text || '';
  ui.resultStatus.textContent = !known ? 'Chờ xác nhận loại' : document.status === 'SUCCESS' ? 'Nhận diện thành công'
    : document.status === 'VERIFIED' ? 'Đã xác nhận' : 'Cần duyệt';
  ui.resultStatus.className = 'status ' + (['SUCCESS', 'VERIFIED'].includes(document.status) ? 'success' : 'review');
  if (known && employee && document.grade_status !== 'CONFIRMED') { ui.resultStatus.textContent = 'Cần xác nhận cấp bậc'; ui.resultStatus.className = 'status review'; }
  if (document.revoked_at) {
    ui.resultStatus.textContent = 'Đã thu hồi';
    ui.resultStatus.className = 'status revoked';
  }
  ui.revokeBtn.hidden = !persisted || Boolean(document.revoked_at);
  ui.restoreBtn.hidden = !persisted || !document.revoked_at;
  ui.lifecycleInfo.textContent = document.revoked_at
    ? `Đã thu hồi lúc ${new Date(document.revoked_at).toLocaleString('vi-VN')}. Lý do: ${document.revoked_reason || ''}. Khôi phục trước khi chỉnh sửa.`
    : 'Đang có hiệu lực. Thu hồi giữ nguyên ảnh gốc và thông tin đã lưu.';
  ui.documentImageLink.href = `/api/documents/${encodeURIComponent(document.id)}/image`;
  ui.documentImageLink.hidden = !persisted;
  const events = document.lifecycle_history || [];
  ui.lifecycleHistory.hidden = !events.length;
  ui.lifecycleEvents.replaceChildren(...events.map((entry) => el('li', `${new Date(entry.created_at).toLocaleString('vi-VN')} · ${entry.action === 'revoke' ? 'Thu hồi' : 'Khôi phục'}${entry.reason ? ': ' + entry.reason : ''} · Danh tính chưa xác minh`)));
  ui.warnings.hidden = !document.warnings?.length;
  ui.warnings.textContent = document.warnings?.map((warning) => '• ' + warning).join('\n') || '';
  ui.ngayDieuChuyen.name = employee ? 'ngay_gia_nhap' : appointment || concurrent ? 'ngay_hieu_luc' : 'ngay_dieu_chuyen';
  const hiddenFields = {dienThoai:false, congTrinhCu:appointment,
    congTrinhMoi:employee || appointment || concurrent, chucVu:appointment};
  for (const [id, hidden] of Object.entries(hiddenFields)) {
    $(id).closest('label').hidden = hidden;
    $(id).disabled = hidden;
  }
  for (const label of ui.reviewForm.querySelectorAll('[data-appointment-field]')) {
    label.hidden = !appointment;
    label.querySelector('input').disabled = !appointment;
  }
  for (const label of ui.reviewForm.querySelectorAll('[data-concurrent-field]')) {
    label.hidden = !concurrent;
    label.querySelector('input,textarea').disabled = !concurrent;
  }
  for (const label of ui.reviewForm.querySelectorAll('[data-employee-field]')) {
    label.hidden = !employee;
    label.querySelector('input').disabled = !employee;
  }
  $('congTrinhCuLabel').textContent = employee ? 'CÔNG TÁC TẠI' : 'CÔNG TRÌNH HIỆN TẠI';
  // Điều chuyển: current role and email come from Article 1 too (optional fields).
  const transfer = known && recordType(document) === 'TRANSFER_DECISION';
  for (const id of ['chucVuCu', 'emailKiemNhiem']) {
    if (!transfer) continue;
    $(id).closest('label').hidden = false;
    $(id).disabled = false;
  }
  $('chucVuCuLabel').textContent = transfer ? 'CHỨC VỤ HIỆN TẠI' : 'CHỨC VỤ CŨ';
  // Kiêm nhiệm keeps the current role: label it as such, never as a replaced role.
  $('chucVuLabel').textContent = concurrent ? 'CHỨC VỤ HIỆN TẠI' : transfer ? 'CHỨC VỤ SAU ĐIỀU CHUYỂN' : 'CHỨC VỤ';
  $('dateLabel').textContent = employee ? 'NGÀY GIA NHẬP' : appointment || concurrent ? 'NGÀY HIỆU LỰC' : 'NGÀY ĐIỀU CHUYỂN';
  $('dateHint').textContent = employee ? 'Ngày: dd/mm/yyyy. Ngày gia nhập không lấy từ ngày sinh hay ngày bắt đầu công tác.' : appointment
    ? 'Ngày hiệu lực lấy trong Điều 1. Định dạng dd/mm/yyyy.' : concurrent
    ? 'Ngày hiệu lực lấy sau "kể từ ngày" trong Điều 1, không dùng ngày sinh. Định dạng dd/mm/yyyy.' : 'Ngày điều chuyển: dd/mm/yyyy.';
  for (const key of fieldKeys(document)) {
    ui.reviewForm.elements[key].value = key.startsWith('ngay_') ? fmtDate(document[key]) : (document[key] || '');
    ui.reviewForm.elements[key].required = !employee && !appointment && !concurrent && !TRANSFER_OPTIONAL.has(key);
  }
  clearDateError();
  markFields(document);
  syncReviewNav();
  formBaseline = formSnapshot();
  transition(!known ? 'CLASSIFICATION_REVIEW' : document.extraction_status === 'REVIEW' || !['SUCCESS','VERIFIED'].includes(document.status) ? 'OCR_REVIEW' : persisted ? 'SAVED' : 'READY_TO_SAVE');
  syncUploadState();
  if (focus) scrollToResult();
}

ui.reviewForm.addEventListener('input', (event) => {
  const label = event.target.closest?.('label');
  if (label?.classList.contains('field-missing') && event.target.value.trim()) label.classList.remove('field-missing');
  refreshDirty();
});
function formSnapshot() {
  if (!current?.id || !confirmedType(current)) return '';
  const values = fieldKeys(current).filter((key) => key !== 'ngay_ky').map((key) => (ui.reviewForm.elements[key]?.value || '').trim());
  return JSON.stringify([values, recordType(current) === 'NEW_EMPLOYEE' ? [$('capBac').value, gradeChoice.confirmation] : null]);
}
function formDirty() { return Boolean(current?.id) && formSnapshot() !== formBaseline; }
function restingPhase(document) {
  return !confirmedType(document) ? 'CLASSIFICATION_REVIEW'
    : document.extraction_status === 'REVIEW' || !['SUCCESS','VERIFIED'].includes(document.status) ? 'OCR_REVIEW' : 'SAVED';
}
function refreshDirty() {
  if (!current || !confirmedType(current) || current.revoked_at || saving || uploading || lifecycleBusy) return;
  if (formDirty()) transition('READY_TO_SAVE', {persistence_status:'DIRTY'});
  else transition(restingPhase(current), {persistence_status:'SAVED'});
  syncUploadState();
}

ui.submitBtn.addEventListener('click', async () => {
  if (ui.submitBtn.disabled) return;
  if (batchItems.length) {
    await processBatch(batchItems.filter(item => item.state === 'QUEUED'));
    return;
  }
  uploading = true;
  const revision = viewRevision;
  transition('CLASSIFYING', {classification_status:'PROCESSING',extraction_status:'PROCESSING',persistence_status:'PROCESSING'});
  $('classificationInfo').textContent = 'Đang đọc ảnh và kiểm tra loại tài liệu. Vui lòng chờ.';
  syncUploadState();
  try {
    $('ocrProgress').removeAttribute('value');
    $('ocrProgressLabel').textContent = 'Đang đọc ảnh và phân loại tài liệu…';
    const result = await postImage(selectedFile);
    if (revision !== viewRevision) return;
    notice(result.document.ocr_failed ? 'Đã lưu ảnh, nhận diện thất bại — có thể thử lại (tải lại đúng ảnh này).'
      : result.reclassified ? `Ảnh đã có trong hệ thống: đã đọc lại cùng hồ sơ và phân loại ${TYPE_NAMES[recordType(result.document)]}. Kiểm tra rồi xác nhận.`
      : result.duplicate && result.document.revoked_at ? 'Hồ sơ trùng ảnh đã thu hồi. Đang mở kết quả đã lưu, OCR không chạy lại.' : result.duplicate ? 'Ảnh đã tồn tại — mở hồ sơ hiện có. OCR không chạy lại.'
      : !confirmedType(result.document) ? 'Đã lưu — cần xác nhận loại tài liệu ở bước 02.'
      : ['SUCCESS', 'VERIFIED'].includes(result.document.status) ? 'Đã nhận diện và lưu tự động.' : 'Đã lưu — cần kiểm tra thông tin.');
    renderDocument(result.document);
    await loadHistory();
  } catch (error) {
    if (revision !== viewRevision) return;
    transition('ERROR', {classification_status:'PENDING',extraction_status:'NOT_STARTED',persistence_status:'UNSAVED'});
    notice(error.message, true);
  } finally {
    uploading = false;
    syncUploadState();
  }
});

ui.reviewForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const draft = event.submitter === $('saveDraftBtn');
  if (draft && !formDirty()) return;
  const advance = advanceAfterSave;
  advanceAfterSave = false;
  if (current?.revoked_at || lifecycleBusy) return;
  if (!current || saving || uploading) return;
  // Decide the next record before saving: the saved one may leave the queue.
  const nextId = advance ? (reviewNeighbor(1) || reviewIds.find((id) => id !== current.id) || null) : null;
  let succeeded = false;
  // Ngày ký is not edited in the form; omitting it keeps a value OCR read.
  const body = Object.fromEntries(fieldKeys(current).filter((key) => key !== 'ngay_ky').map((key) => [key, ui.reviewForm.elements[key].value.trim()]));
  if (recordType(current) === 'NEW_EMPLOYEE' && gradeChoice.confirmation && gradeChoice.title === body.chuc_vu) body.grade = gradeChoice.confirmation;
  body.verify = !draft;
  if (current.updated_at) body.expected_updated_at = current.updated_at;
  const dateLabels = {ngay_ky:'Ngày ký', ngay_hieu_luc:'Ngày hiệu lực', ngay_gia_nhap:'Ngày gia nhập', ngay_sinh:'Ngày sinh', ngay_bat_dau_cong_tac:'Ngày bắt đầu công tác'};
  for (const key of Object.keys(body).filter(key => key.startsWith('ngay_'))) {
    try {
      body[key] = isoDate(body[key], dateLabels[key]);
    } catch (error) {
      const input = ui.reviewForm.elements[key];
      input.setAttribute('aria-invalid', 'true');
      ui.dateError.textContent = error.message;
      ui.dateError.hidden = false;
      input.focus();
      notice(error.message, true);
      return;
    }
  }
  saving = true;
  transition('SAVING', {persistence_status:'SAVING'});
  const documentId = current.id;
  const pendingGradeChoice = recordType(current) === 'NEW_EMPLOYEE' && gradeChoice.manual && !body.grade && $('capBac').value !== (current.cap_bac || '');
  ui.reviewFields.disabled = true;
  ui.reviewForm.setAttribute('aria-busy', 'true');
  syncUploadState();
  try {
    const data = await request(`/api/documents/${documentId}`, {
      method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    renderDocument(data.document, {focus: !nextId});
    succeeded = true;
    const savedStatus = data.document.status;
    notice(pendingGradeChoice ? 'Đã lưu thay đổi. Lựa chọn cấp bậc chưa xác nhận chưa được áp dụng; xác nhận cấp bậc rồi lưu lại.'
      : draft ? (savedStatus === 'VERIFIED' ? 'Đã lưu thay đổi. Hồ sơ vẫn ở trạng thái đã xác nhận.' : 'Đã lưu thay đổi. Hồ sơ vẫn cần duyệt — bấm Xác nhận đã duyệt khi đã kiểm tra.')
      : savedStatus === 'VERIFIED' ? 'Đã xác nhận đã duyệt.' : 'Đã lưu, nhưng hồ sơ còn thiếu thông tin bắt buộc nên vẫn cần duyệt.');
    await loadHistory();
  } catch (error) {
    transition('ERROR', {persistence_status:'DIRTY'});
    notice(error.message, true);
    if (error.status === 409) {
      // Someone else saved first: show their version (new token) but keep this
      // user's typed values as an unsaved draft, so nothing typed is lost.
      const draftValues = Object.fromEntries(fieldKeys(current).filter((key) => key !== 'ngay_ky')
        .map((key) => [key, ui.reviewForm.elements[key]?.value ?? '']));
      try {
        const fresh = await request(`/api/documents/${encodeURIComponent(documentId)}`);
        renderDocument(fresh.document);
        if (current?.id === documentId && !current.revoked_at && confirmedType(current)) {
          for (const [key, value] of Object.entries(draftValues)) if (ui.reviewForm.elements[key]) ui.reviewForm.elements[key].value = value;
          refreshDirty();
          notice('Hồ sơ vừa được người khác lưu. Bản nháp của bạn vẫn còn trong form (chưa lưu); kiểm tra rồi bấm Lưu thay đổi nếu muốn ghi lên bản mới nhất.', true);
        }
        await loadHistory();
      } catch { /* Keep the conflict visible if a refresh also fails. */ }
    }
  } finally {
    saving = false;
    ui.reviewFields.disabled = false;
    ui.saveBtn.disabled = false;
    ui.reviewForm.setAttribute('aria-busy', 'false');
    refreshDirty();  // e.g. a draft kept after a conflict shows as unsaved
    syncUploadState();
  }
  if (succeeded && nextId) await openRecord(nextId);
});

function recordRow(document, index) {
  const keys = recordType(document) === 'NEW_EMPLOYEE' ? EMPLOYEE_EXPORT_KEYS : recordType(document) === 'TRANSFER_DECISION' ? TRANSFER_EXPORT_KEYS : fieldKeys(document);
  return [String(index + 1), ...keys.map(key => {
    // Same as the workbook: NGÀY KÝ falls back to the effective date.
    if (key === 'ngay_ky') return fmtDate(document.ngay_ky || document.ngay_hieu_luc);
    if (key.startsWith('ngay_')) return fmtDate(document[key]);
    if (key === 'cap_bac' && document[key]) return `Cấp ${document[key]}`;
    return document[key] || '';
  })];
}
function fieldTsv(value) {
  return String(value || '').replace(/[\t\r\n]+/g, ' ').trim();
}
function legacyCopy(text) {
  const active = document.activeElement;
  const selection = window.getSelection();
  const ranges = Array.from({ length: selection?.rangeCount || 0 }, (_, index) => selection.getRangeAt(index).cloneRange());
  const field = document.createElement('textarea');
  field.value = text;
  field.readOnly = true;
  field.className = 'clipboard-fallback';
  document.body.append(field);
  field.select();
  try {
    return document.execCommand('copy');
  } finally {
    field.remove();
    if (active instanceof HTMLElement) active.focus();
    if (selection) {
      selection.removeAllRanges();
      for (const range of ranges) selection.addRange(range);
    }
  }
}
async function copyRows(rows) {
  const text = rows.map((row) => row.map(fieldTsv).join('\t')).join('\r\n');
  try {
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(text);
      } catch {
        if (!legacyCopy(text)) throw new Error('Clipboard denied');
      }
    } else if (!legacyCopy(text)) {
      throw new Error('Clipboard unavailable');
    }
    notice('Đã copy. Mở Excel, chọn ô STT rồi nhấn Ctrl+V.');
  } catch {
    notice('Không copy được dữ liệu. Hãy cho phép clipboard hoặc dùng Xuất .xlsx.', true);
  }
}
async function handleCopy(button) {
  if (button.matches(':disabled') || copying) return;
  const recordId = current?.id;
  const edited = {document_type: recordType(current), ...Object.fromEntries(fieldKeys(current).map((key) => [key, ui.reviewForm.elements[key].value]))};
  copying = true;
  syncUploadState();
  try {
    if (button === ui.copyOneBtn && recordId) {
      const fresh = await request(`/api/documents/${encodeURIComponent(recordId)}`);
      if (!exportable(fresh.document)) {
        if (current?.id === recordId) renderDocument(fresh.document);
        await loadHistory();
        notice('Quyết định đã thu hồi. Không copy sang Excel.', true);
        return;
      }
      await copyRows([recordRow(recordType(fresh.document) === 'TRANSFER_DECISION' ? edited : fresh.document, 0)]);
    } else if (button === ui.copyAllBtn) {
      // Recheck server state: another LAN client may have revoked a cached row.
      const query = ui.search.value.trim();
      const data = await request('/api/documents?state=active&limit=1000&document_type=' + typeFilter + (query ? '&q=' + encodeURIComponent(query) : ''));
      await copyRows([TYPE_HEADERS.get(typeFilter), ...data.documents.filter(exportable).map(recordRow)]);
      if (data.total > 1000) notice('Đã copy tối đa 1.000 hồ sơ. Dùng XLSX để lấy đầy đủ dữ liệu.');
    }
  } catch (error) {
    notice('Không copy được dữ liệu: ' + error.message, true);
  } finally {
    copying = false;
    syncUploadState();
    // Disabling a pending copy button may move focus to body. Restore only
    // when the user has not focused another control while the request ran.
    if (document.activeElement === document.body && !button.matches(':disabled')) button.focus();
  }
}
// Use native Invoker Commands, with a single click path for older Edge/Chrome.
if ('CommandEvent' in window) {
  document.addEventListener('command', (event) => {
    if (event.command === '--copy-row' || event.command === '--copy-all') handleCopy(event.source);
  }, true);
} else {
  for (const button of [ui.copyOneBtn, ui.copyAllBtn]) {
    button.addEventListener('click', () => handleCopy(button));
  }
}
// Review queue: active records that are not yet exportable (same rule as the
// workbook). Lets the reviewer step through them without hunting in the table.
const REVIEW_REQUIRED = {
  TRANSFER_DECISION: ['ho_ten', 'chuc_vu', 'cong_trinh_hien_tai', 'cong_trinh_dieu_chuyen', 'ngay_dieu_chuyen'],
  NEW_EMPLOYEE: ['ho_ten', 'chuc_vu', 'ngay_gia_nhap'],
  APPOINTMENT_DECISION: ['ho_ten', 'chuc_vu_moi', 'ngay_hieu_luc'],
  CONCURRENT_APPOINTMENT_DECISION: CONCURRENT_REQUIRED,
};
function markFields(record) {
  const known = confirmedType(record) && !record.revoked_at;
  const required = new Set(known ? REVIEW_REQUIRED[recordType(record)] || [] : []);
  // Values written by "đọc lại" into a not-yet-approved record stay marked until approval.
  const appliedSupplements = record.status !== 'VERIFIED' ? Object.fromEntries(Object.keys(record.supplements?.applied || {}).map((key) => [key, true])) : {};
  const uncertain = recordType(record) === 'NEW_EMPLOYEE' ? {...(record.employee_information?.field_review || {}), ...appliedSupplements}
    : recordType(record) === 'CONCURRENT_APPOINTMENT_DECISION' && !['SUCCESS', 'VERIFIED'].includes(record.persisted_status || record.status) ? record.field_review || {} : {};
  for (const key of new Set([...KEYS, ...EMPLOYEE_FORM_KEYS, ...APPOINTMENT_KEYS, ...CONCURRENT_KEYS])) {
    const input = ui.reviewForm.elements[key];
    const label = input?.closest?.('label');
    if (!label) continue;
    const missing = required.has(key) && !input.disabled && !String(input.value || '').trim();
    label.classList.toggle('field-missing', missing);
    label.classList.toggle('field-uncertain', known && !missing && Boolean(uncertain[key]));
  }
}
function reviewNeighbor(step) {
  if (!reviewIds.length) return null;
  const index = current?.id ? reviewIds.indexOf(current.id) : -1;
  if (index < 0) return step > 0 ? reviewIds[0] : reviewIds[reviewIds.length - 1];
  return reviewIds[index + step] || null;
}
function reviewBusy() {
  return saving || uploading || lifecycleBusy || pendingPastes > 0 || Boolean(document.querySelector('dialog[open]'));
}
function syncReviewNav() {
  const nav = $('reviewNav');
  const index = current?.id ? reviewIds.indexOf(current.id) : -1;
  nav.hidden = !reviewIds.length || !current?.id;
  $('reviewPosition').textContent = index >= 0 ? `Cần duyệt ${index + 1}/${reviewIds.length}`
    : `Hồ sơ này đã đủ điều kiện xuất · còn ${reviewIds.length} hồ sơ cần duyệt`;
  $('reviewPrev').disabled = reviewBusy() || !reviewNeighbor(-1) || index === 0;
  $('reviewNext').disabled = reviewBusy() || !reviewNeighbor(1);
  const editable = Boolean(current?.id) && !current.revoked_at && confirmedType(current);
  $('saveNextBtn').hidden = !editable || !reviewIds.some((id) => id !== current.id);
  $('saveNextBtn').disabled = ui.saveBtn.disabled;
}
function renderPendingCounts(counts, total) {
  if (!counts) return;
  for (const radio of document.querySelectorAll('[name="documentType"]')) {
    let badge = radio.parentElement.querySelector('.count-badge');
    if (!badge) {
      badge = el('span', '', {class: 'count-badge', title: 'Hồ sơ cần duyệt'});
      radio.parentElement.querySelector('span').append(badge);
    }
    const n = radio.value ? counts[radio.value] || 0 : total || 0;
    badge.textContent = String(n);
    badge.hidden = !n;
  }
  $('reviewOnlyCount').textContent = String(total || 0);
  $('reviewOnlyCount').hidden = !total;
}
async function loadReviewQueue() {
  const version = ++reviewQueueVersion;
  try {
    const query = ui.search.value.trim();
    const data = await request('/api/documents?state=active&review=true&limit=1000' + (query ? '&q=' + encodeURIComponent(query) : ''));
    if (version !== reviewQueueVersion) return;
    reviewIds = (data.documents || []).map((record) => record.id);
  } catch {
    if (version === reviewQueueVersion) reviewIds = [];
  }
  syncReviewNav();
}
async function goToReview(step) {
  const id = reviewNeighbor(step);
  if (!id || reviewBusy()) return false;
  if (workflow.persistence_status === 'DIRTY' && !window.confirm('Hồ sơ đang có thay đổi chưa lưu. Bỏ thay đổi và chuyển hồ sơ?')) return true;
  await openRecord(id);
  return true;
}
$('reviewPrev').addEventListener('click', () => void goToReview(-1));
$('reviewNext').addEventListener('click', () => void goToReview(1));
$('saveNextBtn').addEventListener('click', () => {
  if (ui.saveBtn.disabled) return;
  if (!ui.reviewForm.checkValidity()) { ui.reviewForm.reportValidity(); return; }
  advanceAfterSave = true;
  ui.reviewForm.requestSubmit(ui.saveBtn);
});
$('reviewOnly').addEventListener('change', (event) => { reviewOnly = event.target.checked; pageOffset = 0; void loadHistory(); });
document.addEventListener('keydown', (event) => {
  if (event.isComposing || event.repeat) return;
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && ui.reviewForm.contains(event.target)) {
    event.preventDefault();
    if (!ui.saveBtn.disabled) ui.reviewForm.requestSubmit(ui.saveBtn);
    return;
  }
  // Alt+Arrow only acts when there is a record to move to, so browser
  // Back/Forward keep working everywhere else.
  if (event.altKey && !event.ctrlKey && !event.metaKey && (event.key === 'ArrowRight' || event.key === 'ArrowLeft')) {
    const step = event.key === 'ArrowRight' ? 1 : -1;
    const button = step > 0 ? $('reviewNext') : $('reviewPrev');
    if ($('reviewNav').hidden || button.disabled) return;
    event.preventDefault();
    void goToReview(step);
  }
});

// Export: show what goes to each sheet and why records are held back, then
// download via fetch so progress and errors are visible.
const EXPORT_ORDER = ['TRANSFER_DECISION', 'NEW_EMPLOYEE', 'APPOINTMENT_DECISION', 'CONCURRENT_APPOINTMENT_DECISION'];
let exporting = false;
let exportSummaryVersion = 0;
let lastExportSummary = null;
const exportQuery = () => { const query = ui.search.value.trim(); return query ? '?q=' + encodeURIComponent(query) : ''; };
function renderExportSummary(summary) {
  lastExportSummary = summary;
  const box = $('exportSummary');
  if (!summary?.types) { box.hidden = true; $('gradeBatchBtn').hidden = true; return; }
  const parts = EXPORT_ORDER.map((kind) => {
    const entry = summary.types?.[kind] || {exported: 0, excluded: 0, reasons: {}};
    const held = Object.entries(entry.reasons || {}).map(([code, n]) => `${n} ${(summary.reasons?.[code] || code).toLowerCase()}`);
    return `${TYPE_NAMES[kind]}: ${entry.exported} dòng` + (held.length ? ` (chờ: ${held.join(', ')})` : '');
  });
  const unknown = summary.types?.UNKNOWN?.excluded || 0;
  if (unknown) parts.push(`${unknown} hồ sơ chưa xác định loại`);
  const fresh = Number.isInteger(summary.new) ? summary.new : null;
  box.replaceChildren(el('strong', `Excel sẽ xuất ${summary.exported} dòng`), document.createTextNode(' — ' + parts.join(' · ') + '.'),
    ...(fresh === null ? [] : [document.createTextNode(' '), el('strong', `Hồ sơ mới chưa xuất: ${fresh}.`)]));
  $('exportNewBtn').textContent = fresh === null ? '↓ Xuất hồ sơ mới' : `↓ Xuất hồ sơ mới (${fresh})`;
  box.classList.toggle('warn', summary.excluded > 0);
  box.hidden = false;
  const grade = summary.types?.NEW_EMPLOYEE?.reasons?.GRADE_REVIEW || 0;
  $('gradeBatchBtn').hidden = !grade;
  $('gradeBatchBtn').textContent = `Xác nhận cấp bậc (${grade})…`;
}
async function loadExportHistory() {
  try {
    const data = await request('/api/exports?limit=20');
    const list = $('exportHistoryList');
    list.replaceChildren(...data.batches.map((batch) => {
      const item = el('li');
      const when = new Date(batch.created_at).toLocaleString('vi-VN');
      const kinds = Object.entries(batch.counts || {}).map(([kind, n]) => `${TYPE_NAMES[kind] || kind} ${n}`).join(', ');
      // Only a stored original is "the file that was exported"; anything else is a
      // reconstruction from today's data and layout and says so.
      const original = batch.snapshot === 'ORIGINAL';
      const differences = [batch.records_edited_since ? `${batch.records_edited_since} hồ sơ đã sửa sau lần xuất` : '',
        batch.records_missing ? `${batch.records_missing} hồ sơ không còn` : ''].filter(Boolean).join(', ');
      const note = original ? 'Bản gốc đã lưu' : (batch.snapshot === 'PURGED'
        ? 'Bản gốc đã gỡ do xóa vĩnh viễn hồ sơ' : 'Không lưu bản gốc (xuất trước v0.6.7)')
        + ' — chỉ tải được bản tái tạo theo dữ liệu và định dạng hiện tại' + (differences ? ` (${differences})` : '');
      item.append(el('span', `${when} · ${batch.document_count} hồ sơ` + (kinds ? ` (${kinds})` : '')),
        el('small', note, {class: original ? 'export-original' : 'export-reconstructed'}),
        el('button', original ? 'Tải lại bản gốc' : 'Tải bản tái tạo', {type: 'button', class: 'btn outline', 'data-export-batch': batch.id,
          'data-snapshot': batch.snapshot || 'NOT_STORED'}));
      return item;
    }));
    $('exportHistoryCount').textContent = String(data.batches.length);
    $('exportHistory').hidden = !data.batches.length;
  } catch { $('exportHistory').hidden = true; }
}
async function downloadResponse(response, fallbackName) {
  const blob = await response.blob();
  const name = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') || '')?.[1] || fallbackName;
  const url = URL.createObjectURL(blob);
  const link = el('a', '', {href: url, download: name, hidden: ''});
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30_000);
}
$('exportHistoryList').addEventListener('click', async (event) => {
  const button = event.target.closest('[data-export-batch]');
  if (!button) return;
  button.disabled = true;
  try {
    const response = await fetch(`/api/exports/${encodeURIComponent(button.dataset.exportBatch)}.xlsx`, {cache: 'no-store'});
    if (!response.ok) throw new Error(`Máy chủ trả lỗi HTTP ${response.status}`);
    await downloadResponse(response, 'OCR_nhan_su_moi.xlsx');
    const snapshot = response.headers.get('X-OCR-Export-Snapshot') || '';
    notice(snapshot === 'ORIGINAL' ? 'Đã tải lại đúng tệp của lần xuất (bản gốc đã lưu).'
      : 'Đây là bản TÁI TẠO theo dữ liệu và định dạng hiện tại, không phải tệp đã xuất ban đầu.', snapshot !== 'ORIGINAL');
  } catch (error) { notice('Không tải lại được lần xuất: ' + error.message, true); }
  finally { button.disabled = false; }
});
// Export new: only exportable records never exported before; the server marks
// them in the same transaction, so the next click starts from newer records.
$('exportNewBtn').addEventListener('click', async () => {
  if (exporting) return;
  exporting = true;
  const button = $('exportNewBtn');
  button.setAttribute('aria-busy', 'true');
  try {
    const summary = await request('/api/export/summary');
    renderExportSummary(summary);
    if (!summary?.new) {
      notice('Không có hồ sơ mới đủ điều kiện xuất. Hồ sơ cũ đã được xuất ở các lần trước (xem Lịch sử xuất).', true);
      return;
    }
    if (!window.confirm(`Xuất ${summary.new} hồ sơ mới và đánh dấu đã xuất?\nLần sau "Xuất hồ sơ mới" chỉ gồm hồ sơ mới hơn. Không xóa dữ liệu; có thể tải lại trong Lịch sử xuất.`)) return;
    const response = await fetch('/api/exports', {method: 'POST', cache: 'no-store', headers: {'X-OCR-Action': 'confirm'}});
    if (response.status === 409) { notice('Không còn hồ sơ mới để xuất (có thể vừa được xuất ở máy khác).', true); return; }
    if (!response.ok) throw new Error(`Máy chủ trả lỗi HTTP ${response.status}`);
    const count = response.headers.get('X-OCR-Export-Count');
    await downloadResponse(response, 'OCR_nhan_su_moi.xlsx');
    notice(`Đã xuất ${count || summary.new} hồ sơ mới và đánh dấu đã xuất. Lần sau chỉ xuất hồ sơ mới hơn.`);
  } catch (error) {
    notice('Không xuất được Excel: ' + error.message + ' — Nếu tệp không tải về, mở Lịch sử xuất để tải lại.', true);
  } finally {
    exporting = false;
    button.removeAttribute('aria-busy');
    await loadHistory();
  }
});
async function loadExportSummary() {
  const version = ++exportSummaryVersion;
  try {
    const summary = await request('/api/export/summary' + exportQuery());
    if (version === exportSummaryVersion) renderExportSummary(summary);
  } catch {
    if (version === exportSummaryVersion) renderExportSummary(null);
  }
}
ui.exportBtn.addEventListener('click', async () => {
  if (exporting) return;
  exporting = true;
  const label = ui.exportBtn.textContent;
  ui.exportBtn.setAttribute('aria-busy', 'true');
  ui.exportBtn.textContent = 'Đang xuất…';
  try {
    const query = exportQuery();
    const summary = await request('/api/export/summary' + query);
    renderExportSummary(summary);
    if (!summary?.types) throw new Error('Máy chủ chưa hỗ trợ tóm tắt xuất.');
    if (!summary.exported) {
      notice(`Chưa có hồ sơ đủ điều kiện xuất. ${summary.excluded} hồ sơ đang chờ kiểm tra/xác nhận — xem chi tiết phía trên bảng.`, true);
      return;
    }
    const response = await fetch('/api/export.xlsx' + query, {cache: 'no-store'});
    if (!response.ok) throw new Error(`Máy chủ trả lỗi HTTP ${response.status}`);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = el('a', '', {href: url, download: `OCR_nhan_su_${new Date().toISOString().slice(0, 10)}.xlsx`, hidden: ''});
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30_000);
    notice(`Đã tải Excel: ${summary.exported} dòng.` + (summary.excluded ? ` ${summary.excluded} hồ sơ chưa xuất vì còn chờ kiểm tra.` : ''));
  } catch (error) {
    notice('Không xuất được Excel: ' + error.message, true);
  } finally {
    exporting = false;
    ui.exportBtn.removeAttribute('aria-busy');
    ui.exportBtn.textContent = label;
  }
});

// Bulk grade confirmation: only rows whose fields are complete and whose
// suggestion comes from the title mapping. The user still picks every row.
const gradeDialog = $('gradeBatchDialog');
const gradeBody = $('gradeBatchBody');
let gradeBatchBusy = false;
function gradeBatchEligible(record) {
  return recordType(record) === 'NEW_EMPLOYEE' && confirmedType(record) && !record.revoked_at
    && record.grade_status !== 'CONFIRMED' && record.grade_suggestion?.cap_bac
    && EMPLOYEE_KEYS.every((key) => record[key]);
}
function syncGradeBatch() {
  const boxes = [...gradeBody.querySelectorAll('input[type=checkbox]')];
  const checked = boxes.filter((box) => box.checked).length;
  $('gradeBatchAll').checked = boxes.length > 0 && checked === boxes.length;
  $('gradeBatchAll').indeterminate = checked > 0 && checked < boxes.length;
  $('gradeBatchAll').disabled = !boxes.length || gradeBatchBusy;
  $('submitGradeBatch').disabled = !checked || gradeBatchBusy;
  $('submitGradeBatch').textContent = gradeBatchBusy ? 'Đang xác nhận…' : `Xác nhận ${checked} hồ sơ`;
}
$('gradeBatchBtn').addEventListener('click', async () => {
  $('gradeBatchError').textContent = '';
  gradeBody.replaceChildren(el('tr', '')); gradeBody.firstChild.append(el('td', 'Đang tải…', {colspan: '6'}));
  gradeDialog.showModal();
  try {
    const query = ui.search.value.trim();
    const data = await request('/api/documents?state=active&limit=1000&document_type=NEW_EMPLOYEE' + (query ? '&q=' + encodeURIComponent(query) : ''));
    const pending = data.documents.filter((record) => record.grade_status !== 'CONFIRMED');
    const eligible = pending.filter(gradeBatchEligible);
    const rows = eligible.map((record) => {
      const row = el('tr', '', {'data-id': record.id, 'data-grade': record.grade_suggestion.cap_bac});
      const pick = el('td', '');
      pick.append(el('input', '', {type: 'checkbox', 'aria-label': 'Chọn ' + record.ho_ten}));
      const image = el('td', '');
      const view = el('button', 'Xem', {type: 'button', class: 'btn outline'});
      view.addEventListener('click', () => openViewer(record.image_url, record.filename || 'Ảnh gốc'));
      image.append(view);
      row.append(pick, el('td', record.ho_ten), el('td', record.chuc_vu), el('td', fmtDate(record.ngay_gia_nhap)),
        el('td', 'Cấp ' + record.grade_suggestion.cap_bac), image);
      return row;
    });
    if (!rows.length) { const row = el('tr', ''); row.append(el('td', 'Không có hồ sơ đủ điều kiện xác nhận hàng loạt.', {colspan: '6'})); rows.push(row); }
    gradeBody.replaceChildren(...rows);
    const skipped = pending.length - eligible.length;
    $('gradeBatchSkipped').textContent = skipped ? `${skipped} hồ sơ khác còn thiếu thông tin hoặc chưa có đề xuất cấp bậc — mở từng hồ sơ để bổ sung.` : '';
  } catch (error) {
    gradeBody.replaceChildren();
    $('gradeBatchError').textContent = 'Không tải được danh sách: ' + error.message;
  }
  syncGradeBatch();
});
gradeBody.addEventListener('change', syncGradeBatch);
$('gradeBatchAll').addEventListener('change', (event) => {
  for (const box of gradeBody.querySelectorAll('input[type=checkbox]')) box.checked = event.target.checked;
  syncGradeBatch();
});
$('cancelGradeBatch').addEventListener('click', () => { if (!gradeBatchBusy) gradeDialog.close(); });
gradeDialog.addEventListener('cancel', (event) => { if (gradeBatchBusy) event.preventDefault(); });
$('gradeBatchForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const items = [...gradeBody.querySelectorAll('tr')].filter((row) => row.querySelector('input:checked'))
    .map((row) => ({id: row.dataset.id, cap_bac: row.dataset.grade}));
  if (!items.length || gradeBatchBusy) return;
  gradeBatchBusy = true; syncGradeBatch();
  $('gradeBatchError').textContent = '';
  try {
    const data = await request('/api/employee-grade/confirm-batch', {method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-OCR-Action': 'confirm'}, body: JSON.stringify({items})});
    const failed = data.results.filter((result) => !result.ok);
    for (const result of data.results) {
      const row = gradeBody.querySelector(`tr[data-id="${CSS.escape(result.id)}"]`);
      if (result.ok) row?.remove();
      else if (row) row.lastElementChild.replaceChildren(el('small', result.detail, {class: 'field-error'}));
    }
    notice(`Đã xác nhận cấp bậc ${data.confirmed} hồ sơ.` + (failed.length ? ` ${failed.length} hồ sơ chưa xác nhận được.` : ''), failed.length > 0);
    if (!failed.length) gradeDialog.close();
    else $('gradeBatchError').textContent = `${failed.length} hồ sơ chưa xác nhận được — xem lý do ở từng dòng.`;
    if (current && data.results.some((result) => result.ok && result.id === current.id)) {
      renderDocument(data.results.find((result) => result.id === current.id).document, {focus: false});
    }
    await loadHistory();
  } catch (error) {
    $('gradeBatchError').textContent = 'Không xác nhận được: ' + error.message;
  } finally {
    gradeBatchBusy = false; syncGradeBatch();
  }
});

function el(tag, text, attributes = {}) {
  const node = document.createElement(tag);
  node.textContent = text ?? '';
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}
function yieldToMain() {
  return window.scheduler?.yield ? window.scheduler.yield() : new Promise((resolve) => setTimeout(resolve, 0));
}
function historyCheckbox(label, attributes) {
  const wrapper = el('label', '', {class: 'history-check'});
  wrapper.append(el('input', '', {type: 'checkbox', 'aria-label': label, ...attributes}));
  return wrapper;
}

function syncBulkSelection() {
  const visible = historyReady && bulkLimit > 0 && ui.stateFilter.value === 'revoked';
  const busy = !visible || bulkPreviewBusy || lifecycleBusy || uploading || saving;
  const count = matchingBatch?.count ?? selectedRevoked.size;
  const inputs = [...ui.historyBody.querySelectorAll('[data-select-revoked]')];
  for (const input of inputs) {
    input.checked = matchingBatch ? matchingBatch.document_ids.includes(input.value) : selectedRevoked.has(input.value);
    input.disabled = busy || Boolean(matchingBatch);
  }
  const all = $('selectRevokedPage');
  if (all) {
    const checked = inputs.filter(input => input.checked).length;
    all.checked = inputs.length > 0 && checked === inputs.length;
    all.indeterminate = checked > 0 && !all.checked;
    all.disabled = busy || inputs.length === 0 || Boolean(matchingBatch);
  }
  $('bulkDeleteTools').hidden = !visible;
  const matching = $('selectMatchingRevoked');
  matching.hidden = bulkTotal <= inputs.length || Boolean(matchingBatch);
  matching.disabled = busy || bulkTotal > bulkLimit;
  matching.textContent = bulkTotal > bulkLimit ? `Tối đa ${bulkLimit} hồ sơ mỗi lô` : `Chọn tất cả ${bulkTotal} hồ sơ khớp bộ lọc`;
  const scope = matchingBatch ? 'khớp bộ lọc' : 'trên trang này';
  $('bulkSelectionScope').textContent = bulkPreviewBusy ? 'Đang kiểm tra phạm vi…' : count ? `Đã chọn ${count} hồ sơ ${scope}.` : 'Chọn tất cả chỉ áp dụng cho trang này.';
  const clear = $('clearRevokedSelection');
  const remove = $('deleteSelectedRevoked');
  clear.hidden = remove.hidden = count === 0;
  clear.disabled = remove.disabled = busy;
  remove.textContent = `Xóa hẳn ${count} hồ sơ đã chọn`;
}

function clearBulkSelection() {
  selectedRevoked.clear();
  matchingBatch = null;
  syncBulkSelection();
}

function invalidateHistory() {
  historyReady = false;
  deleteAllowed = false;
  clearBulkSelection();
  for (const control of ui.historyBody.querySelectorAll('[data-permanent-delete], .delete-divider')) control.hidden = true;
  historyVersion++;
  historyController?.abort();
  ui.copyAllBtn.disabled = true;
}
async function loadHistory() {
  clearTimeout(debounce);
  invalidateHistory();
  const version = historyVersion;
  historyController = new AbortController();
  ui.historyTable.setAttribute('aria-busy', 'true');
  ui.historyState.textContent = 'Đang tải lịch sử…';
  try {
    const query = ui.search.value.trim();
    const data = await request(`/api/documents?limit=${PAGE_SIZE}&offset=${pageOffset}&state=` + ui.stateFilter.value + (typeFilter ? '&document_type=' + typeFilter : '') + (reviewOnly ? '&review=true' : '') + (query ? '&q=' + encodeURIComponent(query) : ''), {
      signal: historyController.signal,
    });
    if (version !== historyVersion) return;
    if (pageOffset > 0 && Number.isSafeInteger(data.total) && pageOffset >= data.total) {
      pageOffset = Math.max(0, Math.floor((data.total - 1) / PAGE_SIZE) * PAGE_SIZE);
      return loadHistory();
    }
    deleteAllowed = data.permissions?.permanent_delete === true;
    bulkLimit = deleteAllowed && ui.stateFilter.value === 'revoked' ? data.permissions.permanent_delete_batch_limit || 0 : 0;
    bulkTotal = data.total ?? data.documents.length;
    const documents = data.documents.map(normalizeRecord);
    const headers = TYPE_HEADERS.get(typeFilter) || ['STT', 'HỌ TÊN', 'CHỨC VỤ', 'LOẠI TÀI LIỆU', 'NGÀY HIỆU LỰC'];
    const showImageColumn = ['NEW_EMPLOYEE', 'APPOINTMENT_DECISION', 'CONCURRENT_APPOINTMENT_DECISION'].includes(typeFilter);
    const nameColumn = 1;
    const headerRow = el('tr');
    if (bulkLimit) {
      const cell = el('th', '', {scope: 'col'});
      cell.append(historyCheckbox('Chọn tất cả trên trang', {id: 'selectRevokedPage'}));
      headerRow.append(cell);
    }
    const trailing = showImageColumn ? ['TRẠNG THÁI', 'ẢNH GỐC', 'THAO TÁC'] : ['TRẠNG THÁI', 'THAO TÁC'];
    for (const value of [...headers, ...trailing]) headerRow.append(el('th', value, {scope: 'col'}));
    $('historyHead').replaceChildren(headerRow);
    const fragment = document.createDocumentFragment();
    if (!documents.length) {
      const row = el('tr');
      row.append(el('td', 'Chưa có hồ sơ nào khớp bộ lọc.', { colspan: String(headers.length + trailing.length + Number(Boolean(bulkLimit))), class: 'empty' }));
      fragment.append(row);
    }
    for (let index = 0; index < documents.length; index++) {
      const document = documents[index];
      const row = el('tr', '', { 'data-index': index });
      if (bulkLimit) {
        const cell = el('td');
        if (document.revoked_at) cell.append(historyCheckbox(`Chọn hồ sơ ${document.ho_ten || document.id}`,
          {'data-select-revoked': '', value: document.id}));
        row.append(cell);
      }
      const values = TYPE_FIELDS.has(typeFilter) ? recordRow(document, pageOffset + index) : [String(pageOffset + index + 1), document.ho_ten || '', document.chuc_vu_moi || document.chuc_vu || '', TYPE_NAMES[recordType(document)], fmtDate(document.ngay_hieu_luc || document.ngay_gia_nhap || document.ngay_dieu_chuyen)];
      values.forEach((value, column) => {
        const cell = el('td', column === nameColumn ? '' : value);
        if (typeFilter === 'NEW_EMPLOYEE' && column === 4) {
          const suggestion = document.grade_suggestion?.cap_bac;
          const label = document.grade_status === 'CONFIRMED' ? 'Đã xác nhận'
            : document.grade_status === 'SUGGESTED' || (!value && suggestion) ? 'Đề xuất · cần xác nhận'
            : 'Cần xác nhận';
          cell.textContent = '';
          cell.append(el('span', value || (suggestion ? `Cấp ${suggestion}` : 'Chưa xác định'), {class:'grade-badge'}),
            el('small', label, {class:'ocr-state'}));
        }
        if (column === nameColumn) {
          cell.append(el('button', value || 'Chưa có họ tên', {
            type: 'button', class: 'row-open', 'data-open': index,
            'aria-label': `Mở kết quả: ${value || 'Chưa có họ tên'} (dòng ${index + 1})`,
          }));
        }
        row.append(cell);
      });
      const stateCell = el('td');
      stateCell.append(el('span', document.revoked_at ? 'Đã thu hồi' : 'Đang có hiệu lực', { class: 'status ' + (document.revoked_at ? 'revoked' : 'success') }));
      if (document.exported_at) stateCell.append(el('small', `Đã xuất ${new Date(document.exported_at).toLocaleDateString('vi-VN')}`, {class: 'exported-mark'}));
      stateCell.append(el('small', document.status === 'REVIEW' || recordType(document) === 'UNKNOWN' || (recordType(document) === 'NEW_EMPLOYEE' && document.grade_status !== 'CONFIRMED') ? 'Cần kiểm tra' : document.status === 'VERIFIED' ? 'Đã xác minh' : 'Đã nhận diện', {class: 'ocr-state'}));
      const actionCell = el('td');
      const menu = el('details', '', {class: 'row-menu'});
      menu.append(el('summary', '•••', {'aria-label': `Thao tác: ${document.ho_ten || 'Chưa xác định'} (dòng ${index + 1})`}));
      const actions = el('div', '', {class: 'row-menu-actions'});
      actions.append(el('button', 'Xem chi tiết', {type: 'button', 'data-open': index}), el('button', 'Xem ảnh gốc', {type: 'button', 'data-image': index}));
      if (!document.revoked_at && recordType(document) !== 'UNKNOWN') actions.append(el('button', 'Chỉnh sửa', {type:'button', 'data-open':index}));
      actions.append(el('button', document.revoked_at ? 'Khôi phục' : 'Thu hồi', {
        type: 'button', class: 'btn outline', 'data-lifecycle': document.revoked_at ? 'restore' : 'revoke',
        'aria-label': `${document.revoked_at ? 'Khôi phục' : 'Thu hồi'}: ${document.ho_ten || 'Quyết định'} (dòng ${index + 1})`,
        'aria-haspopup': 'dialog', 'aria-controls': 'lifecycleDialog',
      }));
      if (deleteAllowed && ui.stateFilter.value === 'revoked' && document.revoked_at) {
        const button = el('button', '', {
          type: 'button', class: 'btn delete-permanent', 'data-permanent-delete': '',
          'aria-haspopup': 'dialog', 'aria-controls': 'permanentDeleteDialog',
        });
        button.append(el('span', '🗑', {'aria-hidden': 'true'}), 'Xóa hẳn');
        actions.append(el('hr', '', {class: 'delete-divider'}), button);
      }
      menu.append(actions);
      actionCell.append(menu);
      row.append(stateCell);
      if (showImageColumn) { const imageCell = el('td'); imageCell.append(el('button', 'Xem ảnh', {type:'button',class:'btn outline','data-image':index})); row.append(imageCell); }
      row.append(actionCell);
      fragment.append(row);
      if ((index + 1) % 100 === 0) {
        await yieldToMain();
        if (version !== historyVersion) return;
      }
    }
    history = documents;
    historyReady = true;
    ui.historyBody.replaceChildren(fragment);
    $('previousPage').disabled = pageOffset === 0;
    $('nextPage').disabled = pageOffset + PAGE_SIZE >= data.total;
    $('pageInfo').textContent = `Trang ${Math.floor(pageOffset / PAGE_SIZE) + 1} · ${data.total ?? history.length} hồ sơ`;
    ui.count.textContent = `${data.active_count ?? history.filter((record) => !record.revoked_at).length} đang có hiệu lực · ${data.total ?? history.length} khớp bộ lọc`;
    ui.copyAllBtn.disabled = !history.some((record) => !record.revoked_at);
    syncUploadState();
    ui.historyState.textContent = `Đã tải ${history.length} hồ sơ. Bộ lọc loại tài liệu và hiệu lực áp dụng độc lập.`;
    $('filterSummary').textContent = `${TYPE_NAMES[typeFilter] || 'Tất cả loại'} · ${ui.stateFilter.options[ui.stateFilter.selectedIndex].text}`;
    void loadStatistics();
    void loadExportSummary();
    void loadExportHistory();
    renderPendingCounts(data.pending_counts, data.pending_total);
    void loadReviewQueue();
  } catch (error) {
    if (version !== historyVersion || error.name === 'AbortError') return;
    ui.historyState.textContent = 'Không tải được lịch sử. Bấm Làm mới để thử lại.';
    notice('Không tải được lịch sử: ' + error.message, true);
  } finally {
    if (version === historyVersion) ui.historyTable.setAttribute('aria-busy', 'false');
  }
}
async function openRecord(id) {
  if (!id || uploading || saving || lifecycleBusy || pendingPastes) return;
  const revision = ++viewRevision;
  saving = true;
  syncUploadState();
  try {
    const fresh = await request(`/api/documents/${encodeURIComponent(id)}`);
    if (revision !== viewRevision) return;
    clearPendingImage();
    renderDocument(fresh.document);
  } catch (error) {
    notice('Không mở được Quyết định: ' + error.message, true);
  } finally {
    saving = false;
    syncUploadState();
  }
}
$('batchItems').addEventListener('click', event => {
  const button = event.target.closest('[data-batch-op]');
  if (!button || uploading || saving || lifecycleBusy || batchRestoring || pendingPastes) return;
  const key = Number(button.closest('[data-batch-key]').dataset.batchKey);
  const item = batchItems.find(row => row.key === key);
  if (!item) return;
  const operation = button.dataset.batchOp;
  if (operation === 'open' || operation === 'edit') void openRecord(item.id);
  if (operation === 'remove') {
    void removeBatchItem(item);
    ($('batchItems').querySelector('button') || ui.browseBtn).focus();
  }
  if (operation === 'retry' && item.file) void processBatch([item]);
  if (operation === 'replace') {
    const input = el('input','',{type:'file',accept:ui.fileInput.accept,hidden:''});
    document.body.append(input);
    const removeInput = () => input.remove();
    input.addEventListener('cancel',removeInput,{once:true});
    input.addEventListener('change',()=>{
      const file=input.files[0];
      removeInput();
      if (!file || uploading || !batchItems.includes(item)) return;
      if (item.thumbnailURL) URL.revokeObjectURL(item.thumbnailURL);
      const replacement=queuedItem(file,item.key);
      batchItems[batchItems.indexOf(item)]=replacement;
      void persistBatchItem(replacement);
      renderBatch();
      syncUploadState();
      void buildBatchThumbnails();
    },{once:true});
    input.click();
  }
});
$('expandBatch').addEventListener('click',()=>{
  for (const details of $('batchItems').querySelectorAll('details')) details.open=true;
});
$('clearBatch').addEventListener('click',async()=>{
  if (uploading || saving || lifecycleBusy || batchRestoring || pendingPastes) return;
  await Promise.all(batchItems.map(removeBatchItem));
  $('batchRecovery').hidden = true;
  clearPendingImage();
  resetDocumentForImage();
  transition('EMPTY');
  notice('Đã dọn danh sách ảnh cục bộ.');
  ui.browseBtn.focus();
});
ui.historyBody.addEventListener('click', (event) => {
  if (!(event.target instanceof Element) || event.target.closest('a, .history-check')) return;
  if (event.target.closest('summary')) return;
  const row = event.target.closest('tr[data-index]');
  if (!row) return;
  if (saving || uploading || lifecycleBusy) {
    notice('Vui lòng chờ thao tác hiện tại hoàn tất trước khi mở kết quả khác.', true);
    return;
  }
  const document = history[Number(row.dataset.index)];
  if (event.target.closest('[data-permanent-delete]')) {
    if (!deleteAllowed || ui.stateFilter.value !== 'revoked' || !document?.revoked_at) return;
    openPermanentDelete({record: document});
    return;
  }
  if (event.target.closest('[data-image]') && document) {
    openViewer(`/api/documents/${encodeURIComponent(document.id)}/image`, document.filename || 'Ảnh gốc');
    return;
  }
  const action = event.target.closest('[data-lifecycle]');
  if (document && action) {
    openLifecycle(document, action.dataset.lifecycle);
    return;
  }
  if (document) void openRecord(document.id);
});
ui.stateFilter.addEventListener('change', () => {
  document.querySelectorAll('[name="validity"]').forEach((radio) => { radio.checked = radio.value === ui.stateFilter.value; });
  pageOffset = 0;
  void loadHistory();
});
document.querySelectorAll('[name="validity"]').forEach((radio) => radio.addEventListener('change', () => { ui.stateFilter.value = radio.value; ui.stateFilter.dispatchEvent(new Event('change')); }));
document.querySelectorAll('[name="documentType"]').forEach((radio) => radio.addEventListener('change', () => { typeFilter = radio.value; pageOffset = 0; void loadHistory(); }));
$('previousPage').addEventListener('click', () => { pageOffset = Math.max(0, pageOffset - PAGE_SIZE); void loadHistory(); });
$('nextPage').addEventListener('click', () => { pageOffset += PAGE_SIZE; void loadHistory(); });

ui.historyTable.addEventListener('change', event => {
  const input = event.target;
  if (!(input instanceof HTMLInputElement) || input.disabled || !historyReady || matchingBatch) return;
  if (input.id === 'selectRevokedPage') {
    selectedRevoked.clear();
    if (input.checked) for (const record of history) {
      if (record.revoked_at) selectedRevoked.set(record.id, record.revoked_at);
    }
  } else if (input.matches('[data-select-revoked]')) {
    const record = history.find(row => row.id === input.value && row.revoked_at);
    if (!record) return;
    if (input.checked) selectedRevoked.set(record.id, record.revoked_at);
    else selectedRevoked.delete(record.id);
  } else return;
  syncBulkSelection();
});
$('clearRevokedSelection').addEventListener('click', clearBulkSelection);

async function prepareBulkDelete(payload, matchAll) {
  const version = historyVersion;
  bulkPreviewBusy = true;
  $('bulkDeleteResult').textContent = '';
  syncBulkSelection();
  try {
    const batch = await request(`${BATCH_ENDPOINT}/preview`, {method: 'POST', headers: DELETE_HEADERS, body: JSON.stringify(payload)});
    if (version !== historyVersion) return;
    if (matchAll) {
      selectedRevoked.clear();
      matchingBatch = batch;
    } else {
      bulkPreviewBusy = false;
      syncBulkSelection();
      $('deleteSelectedRevoked').focus();
      openPermanentDelete({batch, version});
    }
  } catch (error) {
    if (version === historyVersion) $('bulkDeleteResult').textContent = error.message;
  } finally {
    bulkPreviewBusy = false;
    syncBulkSelection();
  }
}

$('selectMatchingRevoked').addEventListener('click', () => {
  void prepareBulkDelete({match: {q: ui.search.value.trim(), document_type: typeFilter || null}}, true);
});
$('deleteSelectedRevoked').addEventListener('click', () => {
  if (matchingBatch) openPermanentDelete({batch: matchingBatch, version: historyVersion});
  else void prepareBulkDelete({items: Array.from(selectedRevoked, ([id, revoked_at]) => ({id, revoked_at}))}, false);
});

function openPermanentDelete(target) {
  const {record, batch} = target;
  pendingDelete = target;
  deleteForm.reset();
  deleteError.textContent = '';
  deleteButton.disabled = true;
  $('permanentDeleteTitle').textContent = batch ? `Xóa vĩnh viễn ${batch.count} hồ sơ?` : 'Xóa vĩnh viễn hồ sơ này?';
  $('permanentDeleteRecord').textContent = batch ? `Đã thu hồi · ${batch.count} hồ sơ · Dự kiến dọn ${batch.estimated_images} ảnh.` :
    `${record.ho_ten || record.id} · ${TYPE_NAMES[record.document_type] || 'Chưa xác định loại'} · Đã thu hồi`;
  const sample = $('permanentDeleteSample');
  sample.hidden = !batch;
  sample.replaceChildren();
  if (batch) {
    for (const item of batch.sample) sample.append(el('li', item.name || item.id));
    if (batch.count > batch.sample.length) sample.append(el('li', `Và ${batch.count - batch.sample.length} hồ sơ khác`));
  }
  deleteDialog.showModal();
}

deleteInput.addEventListener('input', () => {
  deleteButton.disabled = lifecycleBusy || deleteInput.value !== DELETE_PHRASE;
});
deleteCancel.addEventListener('click', () => { if (!lifecycleBusy) deleteDialog.close(); });
deleteDialog.addEventListener('cancel', event => { if (lifecycleBusy) event.preventDefault(); });
deleteDialog.addEventListener('close', () => { pendingDelete = null; });
deleteForm.addEventListener('submit', async event => {
  event.preventDefault();
  if (!pendingDelete || !deleteAllowed || lifecycleBusy || deleteInput.value !== DELETE_PHRASE) return;
  const {record, batch, version} = pendingDelete;
  if (batch && version !== historyVersion) return;
  lifecycleBusy = true;
  deleteButton.disabled = deleteCancel.disabled = deleteInput.disabled = true;
  deleteButton.textContent = 'Đang xóa…';
  deleteForm.setAttribute('aria-busy', 'true');
  deleteError.textContent = '';
  syncUploadState();
  try {
    const result = batch ? await request(`${BATCH_ENDPOINT}/${encodeURIComponent(batch.batch_id)}/commit`, {
      method: 'POST', headers: DELETE_HEADERS, body: JSON.stringify({confirmation: DELETE_PHRASE}),
    }) : await request(`/api/documents/${encodeURIComponent(record.id)}/permanent`, {
      method: 'DELETE', headers: DELETE_HEADERS, body: JSON.stringify({confirmation: DELETE_PHRASE, revoked_at: record.revoked_at}),
    });
    deleteDialog.close();
    if (current?.id && (batch ? result.results.some(job => job.document_id === current.id) : current.id === record.id)) {
      clearPendingImage();
      resetDocumentForImage();
      $('employeeImage').removeAttribute('src');
      transition('EMPTY');
      $('documentTypeLabel').textContent = 'Chưa chọn hồ sơ';
    }
    const messages = {
      DELETED: 'Đã xóa vĩnh viễn hồ sơ và ảnh gốc.',
      MISSING: 'Đã xóa vĩnh viễn hồ sơ. Ảnh gốc đã không còn trong kho lưu trữ.',
      RETAINED_SHARED: 'Đã xóa vĩnh viễn hồ sơ. Ảnh gốc vẫn được hồ sơ khác tham chiếu.',
    };
    if (batch) {
      $('bulkDeleteResult').textContent = `Đã xóa ${result.deleted} hồ sơ · Không xóa ${result.failed} · Chờ dọn ${result.pending} ảnh. Mã lô: ${result.batch_id}.`;
    } else {
      const complete = Object.hasOwn(messages, result.cleanup_status);
      notice(complete ? messages[result.cleanup_status] : `Đã xóa hồ sơ. Dọn ảnh chưa hoàn tất. Mã biên nhận: ${result.document_id || record.id}.`, !complete);
    }
    await loadHistory();
    ui.search.focus();
  } catch (error) {
    if (batch && [404, 409, 410].includes(error.status)) {
      deleteDialog.close();
      $('bulkDeleteResult').textContent = `Đã xóa 0 hồ sơ · Không xóa ${batch.count}. ${error.message}`;
      await loadHistory();
      ui.search.focus();
    } else deleteError.textContent = batch ? `${error.message} Mã lô: ${batch.batch_id}.` : error.message;
  } finally {
    lifecycleBusy = false;
    deleteCancel.disabled = deleteInput.disabled = false;
    deleteButton.disabled = !deleteDialog.open || deleteInput.value !== DELETE_PHRASE;
    deleteButton.textContent = 'Xóa vĩnh viễn';
    deleteForm.removeAttribute('aria-busy');
    syncUploadState();
  }
});

function openLifecycle(record, action) {
  if (lifecycleBusy || saving || uploading) return;
  pendingLifecycle = { record, action };
  const revoke = action === 'revoke';
  ui.lifecycleForm.reset();
  ui.lifecycleTitle.textContent = revoke ? 'Thu hồi Quyết định' : 'Khôi phục Quyết định';
  ui.lifecycleDescription.textContent = `${record.ho_ten || 'Quyết định'} — ${revoke ? 'Quyết định sẽ không xuất hiện trong bảng và Excel mặc định.' : 'Quyết định sẽ có hiệu lực trở lại và có thể chỉnh sửa, xuất Excel.'}`;
  ui.reasonLabel.hidden = !revoke;
  ui.revokeReason.required = revoke;
  ui.lifecycleError.textContent = '';
  ui.confirmLifecycleBtn.textContent = revoke ? 'Xác nhận thu hồi' : 'Xác nhận khôi phục';
  ui.lifecycleDialog.showModal();
}
ui.revokeBtn.addEventListener('click', () => current && openLifecycle(current, 'revoke'));
ui.restoreBtn.addEventListener('click', () => current && openLifecycle(current, 'restore'));
ui.cancelLifecycleBtn.addEventListener('click', () => ui.lifecycleDialog.close());
ui.lifecycleDialog.addEventListener('close', () => { pendingLifecycle = null; });
ui.lifecycleForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!pendingLifecycle || lifecycleBusy) return;
  const target = pendingLifecycle;
  const reason = ui.revokeReason.value.trim();
  if (target.action === 'revoke' && !reason) {
    ui.lifecycleError.textContent = 'Vui lòng nhập lý do thu hồi.';
    ui.revokeReason.focus();
    return;
  }
  lifecycleBusy = true;
  ui.confirmLifecycleBtn.disabled = true;
  ui.revokeReason.disabled = true;
  ui.lifecycleForm.setAttribute('aria-busy', 'true');
  ui.lifecycleError.textContent = '';
  syncUploadState();
  try {
    const data = await request(`/api/documents/${encodeURIComponent(target.record.id)}/${target.action}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-OCR-Action': 'confirm' },
      body: JSON.stringify(target.action === 'revoke' ? { reason } : {}),
    });
    if (ui.lifecycleDialog.open) ui.lifecycleDialog.close();
    renderDocument(data.document);
    notice(target.action === 'revoke' ? 'Đã thu hồi Quyết định. Ảnh và dữ liệu OCR được giữ nguyên.' : 'Đã khôi phục Quyết định.');
    await loadHistory();
    ui.resultTitle.focus();
  } catch (error) {
    ui.lifecycleError.textContent = error.message;
    notice(error.message, true);
    if (error.status === 409) {
      try {
        const fresh = await request(`/api/documents/${encodeURIComponent(target.record.id)}`);
        renderDocument(fresh.document);
        await loadHistory();
      } catch { /* Keep the original operation error visible. */ }
    }
  } finally {
    lifecycleBusy = false;
    ui.confirmLifecycleBtn.disabled = false;
    ui.revokeReason.disabled = false;
    ui.lifecycleForm.setAttribute('aria-busy', 'false');
    syncUploadState();
  }
});
ui.refreshBtn.addEventListener('click', () => void loadHistory());
ui.search.addEventListener('input', () => {
  pageOffset = 0;
  clearTimeout(debounce);
  invalidateHistory();
  ui.historyTable.setAttribute('aria-busy', 'false');
  ui.historyState.textContent = 'Đang lọc lịch sử…';
  debounce = setTimeout(loadHistory, 300);
});
window.addEventListener('pagehide', (event) => {
  if (event.persisted) return; // Preserve object URLs when restored from bfcache.
  selectionVersion++;
  historyController?.abort();
  clearTimeout(debounce);
  if (previewURL) URL.revokeObjectURL(previewURL);
  for (const url of pendingURLs) URL.revokeObjectURL(url);
  pendingURLs.clear();
});

async function boot() {
  // Neither request depends on the other.
  await Promise.all([loadHistory(), (async () => {
    try {
      const health = await request('/api/health');
      ui.health.textContent = health.ocr === 'ready' ? '● PostgreSQL & OCR sẵn sàng' : '● PostgreSQL OK · Thiếu tiếng Việt OCR';
      ui.health.classList.toggle('error', health.ocr !== 'ready');
    } catch (error) {
      ui.health.textContent = '● Không kết nối PostgreSQL';
      ui.health.classList.add('error');
      notice(error.message, true);
    }
  })()]);
}
void boot();
void restoreBatch();

async function loadStatistics() {
  try {
    const data = await request('/api/statistics');
    for (const [id, key] of [['statTotal', 'total'], ['statTransfer', 'transfer'], ['statEmployee', 'new_employee'], ['statRevoked', 'revoked']]) $(id).textContent = new Intl.NumberFormat('vi-VN').format(data[key]);
  } catch {
    for (const id of ['statTotal', 'statTransfer', 'statEmployee', 'statRevoked']) $(id).textContent = '—';
  }
}
$('classifyForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!current || saving || uploading || lifecycleBusy || !$('manualType').value) return;
  if (!window.confirm('Xác nhận loại tài liệu và đọc lại ảnh? Kết quả nháp hiện tại sẽ được trích xuất lại.')) return;
  saving = true;
  const revision = viewRevision;
  transition('CLASSIFYING', {classification_status:'PROCESSING',extraction_status:'PROCESSING'});
  syncUploadState();
  try {
    const data = await request(`/api/documents/${encodeURIComponent(current.id)}/classify`, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-OCR-Action': 'confirm'}, body: JSON.stringify({document_type: $('manualType').value})});
    if (revision !== viewRevision) return;
    renderDocument(data.document);
    await loadHistory();
    notice('Đã xác nhận loại. Kiểm tra các trường và lưu chỉnh sửa.');
  } catch (error) { transition('CLASSIFICATION_REVIEW', {classification_status:'REVIEW',extraction_status:'NOT_RUN'}); notice(error.message, true); }
  finally { saving = false; syncUploadState(); }
});
let zoom = 0;
$('infoBoxBtn').addEventListener('click',async()=>{
  if(!current?.id)return;
  const id=current.id, selection=selectionVersion;
  const url=`/api/documents/${encodeURIComponent(id)}/information-box`;
  $('infoBoxBtn').disabled=true;
  try {
    const response=await fetch(url);
    if(!response.ok)throw new Error('Chưa xác định được khung. Hãy xem ảnh gốc.');
    const blob=await response.blob();
    if(current?.id!==id || selectionVersion!==selection)return;
    if(informationBoxURL)URL.revokeObjectURL(informationBoxURL);
    informationBoxURL=URL.createObjectURL(blob);
    $('infoBoxBtn').disabled=false;
    $('infoBoxBtn').focus();
    openViewer(informationBoxURL,'Khung đề xuất để đối chiếu với ảnh gốc; kiểm tra dấu và ranh giới.');
  } catch(error){if(current?.id===id && selectionVersion===selection)notice(error.message,true);}
  finally{$('infoBoxBtn').disabled=false;}
});
const viewer = document.querySelector('.dialog-image-wrap');
function setZoom(value) {
  zoom = Math.max(0, Math.min(4, value));
  ui.largePreview.style.width = zoom ? `${Math.round(ui.largePreview.naturalWidth * zoom)}px` : '100%';
  ui.largePreview.style.maxWidth = zoom ? 'none' : '100%';
  ui.largePreview.style.maxHeight = zoom ? 'none' : '65dvh';
  $('zoomValue').textContent = zoom ? `${Math.round(zoom * 100)}%` : 'Vừa khung';
}
// Signing date review: the stored original image itself (no copy), framed on
// the letterhead line located by OCR. A located frame is a position aid only:
// the handwritten digits are never read or filled in by the system.
const SIGNING_LOCATED = 'Khung tự định vị theo dòng in "ngày … tháng … năm" để tham khảo. Hệ thống không đọc chữ số viết tay.';
const SIGNING_UNLOCATED = 'Chưa định vị chắc dòng ngày ký — đang hiển thị toàn bộ ảnh gốc. Phóng to và kéo để tìm dòng "ngày … tháng … năm".';
function signingApply() {
  $('signingImage').style.transform = `translate(${signing.x}px,${signing.y}px) scale(${signing.scale})`;
  $('signingZoomLevel').textContent = $('signingImage').naturalWidth ? `${Math.round(signing.scale * 100)}%` : '';
}
function signingFrame(whole = false) {
  const viewport = $('signingViewport'), image = $('signingImage');
  const width = viewport.clientWidth, height = viewport.clientHeight;
  if (!image.naturalWidth || !width || !height) return;
  const [l, t, r, b] = !whole && signing.region ? signing.region.bbox : [0, 0, image.naturalWidth, image.naturalHeight];
  signing.scale = Math.min(width / (r - l), height / (b - t));
  signing.x = (width - (r - l) * signing.scale) / 2 - l * signing.scale;
  signing.y = (height - (b - t) * signing.scale) / 2 - t * signing.scale;
  signing.moved = false;
  signingApply();
}
function signingZoom(factor, cx, cy) {
  const viewport = $('signingViewport');
  if (!$('signingImage').naturalWidth) return;
  cx ??= viewport.clientWidth / 2; cy ??= viewport.clientHeight / 2;
  const next = Math.min(8, Math.max(.02, signing.scale * factor)), ratio = next / signing.scale;
  signing.x = cx - (cx - signing.x) * ratio; signing.y = cy - (cy - signing.y) * ratio;
  signing.scale = next; signing.moved = true;
  signingApply();
}
function signingStatus(region) {
  signing.region = region;
  $('signingPanel').classList.toggle('unlocated', !region);
  $('signingStatus').textContent = region ? SIGNING_LOCATED : SIGNING_UNLOCATED;
  $('signingFit').disabled = !region;
  $('signingViewport').dataset.located = region ? 'true' : 'false';
}
async function showSigning(document) {
  const token = ++signing.token, image = $('signingImage');
  $('signingPanel').hidden = !document;
  signing.region = null; signing.id = document?.id || null;
  if (!document) { image.removeAttribute('src'); delete $('signingViewport').dataset.located; return; }
  $('signingPanel').classList.remove('unlocated');
  $('signingStatus').textContent = 'Đang định vị dòng ngày ký trên ảnh gốc…';
  $('signingValue').textContent = document.ngay_ky
    ? `Ngày ký OCR đã đọc: ${fmtDate(document.ngay_ky)}.`
    : 'Chưa đọc được ngày ký — cột NGÀY KÝ trong Excel dùng Ngày hiệu lực.';
  $('signingFit').disabled = true;
  const loaded = new Promise(resolve => { image.onload = () => resolve(true); image.onerror = () => resolve(false); });
  image.src = `/api/documents/${encodeURIComponent(document.id)}/image`;
  let region = null;
  try {
    const response = await fetch(`/api/documents/${encodeURIComponent(document.id)}/signing-region`);
    if (response.ok) region = (await response.json()).region || null;
  } catch { region = null; }
  const ok = await loaded;
  if (token !== signing.token) return;
  if (!ok) { $('signingStatus').textContent = 'Không tải được ảnh gốc.'; return; }
  // A box measured on a differently oriented/sized image is not shown as located.
  const box = region?.bbox, size = region?.image_size;
  const valid = Array.isArray(box) && box.length === 4 && box[0] < box[2] && box[1] < box[3]
    && (!size || (size[0] === image.naturalWidth && size[1] === image.naturalHeight))
    && box[2] <= image.naturalWidth && box[3] <= image.naturalHeight;
  signingStatus(valid ? region : null);
  signingFrame();
}
$('signingZoomIn').addEventListener('click', () => signingZoom(1.25));
$('signingZoomOut').addEventListener('click', () => signingZoom(.8));
$('signingFit').addEventListener('click', () => signingFrame());
$('signingWhole').addEventListener('click', () => signingFrame(true));
$('signingOriginal').addEventListener('click', () => { if (signing.id) openViewer(`/api/documents/${encodeURIComponent(signing.id)}/image`, 'Ảnh gốc — đối chiếu dòng ngày ký'); });
{
  const viewport = $('signingViewport');
  viewport.addEventListener('wheel', event => {
    event.preventDefault();
    const rect = viewport.getBoundingClientRect();
    signingZoom(event.deltaY < 0 ? 1.15 : 1 / 1.15, event.clientX - rect.left, event.clientY - rect.top);
  }, {passive:false});
  viewport.addEventListener('pointerdown', event => {
    if (event.button !== 0) return;
    signing.drag = {x:event.clientX - signing.x, y:event.clientY - signing.y};
    viewport.setPointerCapture(event.pointerId); viewport.classList.add('dragging');
  });
  viewport.addEventListener('pointermove', event => {
    if (!signing.drag) return;
    signing.x = event.clientX - signing.drag.x; signing.y = event.clientY - signing.drag.y;
    signing.moved = true; signingApply();
  });
  for (const name of ['pointerup', 'pointercancel', 'lostpointercapture'])
    viewport.addEventListener(name, () => { signing.drag = null; viewport.classList.remove('dragging'); });
  viewport.addEventListener('keydown', event => {
    const step = 40, moves = {ArrowLeft:[step,0], ArrowRight:[-step,0], ArrowUp:[0,step], ArrowDown:[0,-step]};
    if (event.key === '+' || event.key === '=') signingZoom(1.25);
    else if (event.key === '-') signingZoom(.8);
    else if (event.key === '0') signingFrame();
    else if (moves[event.key]) { signing.x += moves[event.key][0]; signing.y += moves[event.key][1]; signing.moved = true; signingApply(); }
    else return;
    event.preventDefault();
  });
  new ResizeObserver(() => { if (!signing.moved) signingFrame(); }).observe(viewport);
}
function openViewer(url, caption) {
  ui.largePreview.src = url;
  ui.previewCaption.textContent = caption;
  setZoom(0);
  ui.previewDialog.showModal();
}
$('zoomIn').addEventListener('click', () => setZoom(zoom ? zoom + .25 : .75));
$('zoomOut').addEventListener('click', () => setZoom(zoom > .25 ? zoom - .25 : 0));
$('zoomFit').addEventListener('click', () => setZoom(0));
let pan;
viewer.addEventListener('pointerdown', (event) => {
  if (!zoom || event.button !== 0) return;
  pan = {x:event.clientX, y:event.clientY, left:viewer.scrollLeft, top:viewer.scrollTop};
  viewer.setPointerCapture(event.pointerId);
});
viewer.addEventListener('pointermove', (event) => { if (pan) { viewer.scrollLeft = pan.left - event.clientX + pan.x; viewer.scrollTop = pan.top - event.clientY + pan.y; } });
for (const name of ['pointerup','pointercancel','lostpointercapture']) viewer.addEventListener(name, () => { pan = null; });

// ---- v0.6.10: "Đọc lại thông tin còn thiếu" ----
// Preview writes nothing. Only ticked fields are applied, against the version the
// preview was based on. Approved/auto-accepted/exported records keep the values
// PENDING (not in the business fields, never exported) until confirmed one by one.
const SUPPLEMENT_LABELS = {ngay_gia_nhap:'Ngày gia nhập', ngay_sinh:'Ngày sinh', chuyen_nganh:'Chuyên ngành', kinh_nghiem:'Kinh nghiệm',
  cong_trinh_hien_tai:'Công tác tại', ngay_bat_dau_cong_tac:'Ngày bắt đầu công tác', so_dien_thoai:'Số điện thoại'};
const CONFIDENCE_LABELS = {HIGH:'Khớp 3 lượt đọc', FORMAT:'Theo nhãn, đúng định dạng', REVIEW:'Cần đối chiếu'};
const rereadDialog = $('rereadDialog');
let rereadState = null;
const supplementValue = (field, value) => field.startsWith('ngay_') ? fmtDate(value) : (value || '');
function syncRereadApply() {
  const count = $('rereadBody').querySelectorAll('input[type=checkbox]:checked').length;
  $('applyReread').disabled = !count || !rereadState?.valid || rereadState.busy;
  $('applyReread').textContent = `Áp dụng ${count} trường đã chọn`;
}
async function runRereadPreview() {
  const docId = current?.id;
  if (!docId) return;
  rereadState = {docId, valid:false, busy:true, proposals:[]};
  $('rereadBody').replaceChildren();
  for (const id of ['rereadAbsent', 'rereadError', 'rereadMode']) $(id).textContent = '';
  $('rereadAgain').hidden = true;
  $('rereadOriginal').href = `/api/documents/${encodeURIComponent(docId)}/image`;
  $('rereadStatus').textContent = 'Đang đọc lại ảnh gốc… Hồ sơ không thay đổi khi chỉ xem đề xuất.';
  syncRereadApply();
  try {
    const data = await request(`/api/documents/${encodeURIComponent(docId)}/reread-preview`, {method:'POST', headers:{'X-OCR-Action':'confirm'}});
    if (rereadState?.docId !== docId) return;
    rereadState = {docId, valid:true, busy:false, basedOn:data.based_on_updated_at, mode:data.mode, proposals:data.proposals};
    $('rereadMode').textContent = data.mode === 'pending'
      ? 'Hồ sơ đã duyệt, đã tự nhận diện thành công hoặc đã xuất: trường được chọn sẽ ở trạng thái "Bổ sung sau duyệt — Chưa kiểm tra", chưa ghi vào hồ sơ và không xuất Excel cho tới khi bạn xác nhận.'
      : 'Hồ sơ chưa duyệt: trường được chọn được ghi vào hồ sơ và đánh dấu cần kiểm tra; duyệt hồ sơ sau khi đối chiếu.';
    $('rereadBody').replaceChildren(...data.proposals.map((item) => {
      const box = el('input', '', {type:'checkbox', value:item.field, 'aria-label':'Áp dụng ' + item.label});
      const row = el('tr');
      row.append(el('th', item.label, {scope:'row'}), el('td', 'Trống'), el('td', supplementValue(item.field, item.proposed)),
        el('td', CONFIDENCE_LABELS[item.confidence] || item.confidence, {class:'confidence-' + item.confidence, title:item.evidence_text || ''}));
      const cell = el('td'); cell.append(box); row.append(cell);
      return row;
    }));
    $('rereadStatus').textContent = data.proposals.length ? `Có ${data.proposals.length} đề xuất cho trường đang trống.` : 'Không có đề xuất mới cho các trường đang trống.';
    $('rereadAbsent').textContent = data.no_evidence.length ? 'Không có bằng chứng trên ảnh: ' + data.no_evidence.map((item) => item.label).join(', ') + '.' : '';
  } catch (error) {
    if (rereadState?.docId !== docId) return;
    rereadState.busy = false;
    $('rereadStatus').textContent = '';
    $('rereadError').textContent = 'Không đọc lại được: ' + error.message;
    $('rereadAgain').hidden = false;
  }
  syncRereadApply();
}
$('rereadBtn').addEventListener('click', () => {
  if (!current?.id || current.revoked_at) return;
  if (formDirty()) { notice('Có thay đổi chưa lưu. Lưu hoặc hoàn tác trước khi đọc lại thông tin còn thiếu.', true); return; }
  rereadDialog.showModal();
  runRereadPreview();
});
$('rereadAgain').addEventListener('click', runRereadPreview);
$('cancelReread').addEventListener('click', () => rereadDialog.close());
$('rereadBody').addEventListener('change', syncRereadApply);
$('rereadForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const state = rereadState;
  if (!state?.valid || state.busy || current?.id !== state.docId) return;
  const chosen = [...$('rereadBody').querySelectorAll('input[type=checkbox]:checked')].map((box) => box.value);
  if (!chosen.length) return;
  const byField = Object.fromEntries(state.proposals.map((item) => [item.field, item]));
  const body = {expected_updated_at: state.basedOn,
    apply: Object.fromEntries(chosen.map((field) => [field, byField[field].proposed])),
    meta: Object.fromEntries(chosen.map((field) => [field, {confidence: byField[field].confidence}]))};
  state.busy = true; syncRereadApply();
  try {
    const data = await request(`/api/documents/${encodeURIComponent(state.docId)}/supplements`, {
      method:'PATCH', headers:{'Content-Type':'application/json', 'X-OCR-Action':'confirm'}, body:JSON.stringify(body)});
    rereadDialog.close();
    renderDocument(data.document, {focus:false});
    notice(data.mode === 'pending' ? `Đã lưu ${chosen.length} trường ở trạng thái chờ kiểm tra — chưa ghi vào hồ sơ, chưa xuất Excel.`
      : `Đã ghi ${chosen.length} trường vào hồ sơ. Hồ sơ vẫn cần duyệt.`);
    await loadHistory();
  } catch (error) {
    state.busy = false;
    if (error.status === 409) {
      // Keep the proposal table as a draft to compare; applying needs a fresh preview.
      state.valid = false;
      $('rereadError').textContent = error.message + ' Bảng đề xuất vẫn giữ để đối chiếu; bấm Đọc lại để lấy đề xuất mới.';
      $('rereadAgain').hidden = false;
    } else {
      $('rereadError').textContent = error.message;
    }
    syncRereadApply();
  }
});
function renderSupplements(document) {
  const show = recordType(document) === 'NEW_EMPLOYEE' && confirmedType(document) && !document.revoked_at && Boolean(document.id);
  const pending = show ? Object.entries(document.supplements?.pending || {}) : [];
  $('supplementPanel').hidden = !pending.length;
  $('supplementList').replaceChildren(...pending.map(([field, item]) => {
    const row = el('li');
    row.append(el('strong', (SUPPLEMENT_LABELS[field] || field) + ':'), el('span', supplementValue(field, item.value)),
      el('small', CONFIDENCE_LABELS[item.confidence] || '', {class:'confidence-' + (item.confidence || 'REVIEW')}),
      el('button', 'Xác nhận đã đối chiếu', {type:'button', class:'btn outline', 'data-supplement-confirm':field}),
      el('button', 'Bỏ', {type:'button', class:'btn outline', 'data-supplement-discard':field}));
    return row;
  }));
}
$('supplementList').addEventListener('click', async (event) => {
  const button = event.target.closest('[data-supplement-confirm],[data-supplement-discard]');
  if (!button || !current?.id) return;
  if (formDirty()) { notice('Có thay đổi chưa lưu. Lưu hoặc hoàn tác trước khi xác nhận bổ sung.', true); return; }
  const field = button.dataset.supplementConfirm || button.dataset.supplementDiscard;
  const confirming = Boolean(button.dataset.supplementConfirm);
  const docId = current.id;
  button.disabled = true;
  try {
    const data = await request(`/api/documents/${encodeURIComponent(docId)}/supplements/review`, {
      method:'PATCH', headers:{'Content-Type':'application/json', 'X-OCR-Action':'confirm'},
      body:JSON.stringify({expected_updated_at: current.updated_at, confirm: confirming ? [field] : [], discard: confirming ? [] : [field]})});
    renderDocument(data.document, {focus:false});
    notice(confirming ? `Đã xác nhận ${SUPPLEMENT_LABELS[field]} sau khi đối chiếu ảnh gốc.` : `Đã bỏ bổ sung ${SUPPLEMENT_LABELS[field]}.`);
    await loadHistory();
  } catch (error) {
    notice(error.message, true);
    if (error.status === 409) {
      try { renderDocument((await request(`/api/documents/${encodeURIComponent(docId)}`)).document, {focus:false}); } catch { /* keep the error visible */ }
    }
    button.disabled = false;
  }
});
