"""Small standards-compliant XLSX exporter using only Python stdlib.

Avoids maintaining a second heavyweight spreadsheet runtime on the OCR server.
All dynamic text values are written as inline strings, never interpreted as formulas.
"""
from __future__ import annotations
from datetime import date
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape

# Legacy single-sheet helper (build_xlsx) and the v0.6.4-and-earlier transfer sheet: 7 columns.
HEADERS = ['STT','HỌ TÊN','CHỨC VỤ','SỐ ĐIỆN THOẠI','CÔNG TRÌNH HIỆN TẠI','CÔNG TRÌNH ĐIỀU CHUYỂN','NGÀY ĐIỀU CHUYỂN']
KEYS = ['ho_ten','chuc_vu','so_dien_thoai','cong_trinh_hien_tai','cong_trinh_dieu_chuyen','ngay_dieu_chuyen']

# Workspace sheet "Điều chuyển" from v0.6.5 (approved 2026-12-11): 9 columns.
TRANSFER_HEADERS = ['STT', 'HỌ TÊN', 'CHỨC VỤ HIỆN TẠI', 'CÔNG TRÌNH HIỆN TẠI', 'CHỨC VỤ SAU ĐIỀU CHUYỂN',
                    'CÔNG TRÌNH SAU ĐIỀU CHUYỂN', 'NGÀY ĐIỀU CHUYỂN', 'SỐ ĐIỆN THOẠI', 'EMAIL']
TRANSFER_KEYS = ['ho_ten', 'chuc_vu_cu', 'cong_trinh_hien_tai', 'chuc_vu', 'cong_trinh_dieu_chuyen',
                 'ngay_dieu_chuyen', 'so_dien_thoai', 'email']


def date_string(value):
    if isinstance(value, date):
        return value.strftime('%d/%m/%Y')
    try:
        return date.fromisoformat(value).strftime('%d/%m/%Y') if value else ''
    except (TypeError, ValueError):
        return str(value or '')


def rows_for_excel(records):
    rows = [HEADERS]
    for i, r in enumerate(records, 1):
        row = [str(i)]
        for k in KEYS:
            v = r.get(k, '')
            row.append(date_string(v) if k == 'ngay_dieu_chuyen' else str(v or ''))
        rows.append(row)
    return rows


def _col(i):
    x = ''
    while i:
        i, remainder = divmod(i - 1, 26)
        x = chr(65 + remainder) + x
    return x


def _inline_cell(value, ref, style=0):
    # XML does not permit certain control characters.
    value = ''.join(c for c in str(value) if ord(c) in (9,10,13) or 32 <= ord(c) <= 0xD7FF or 0xE000 <= ord(c) <= 0xFFFD or 0x10000 <= ord(c) <= 0x10FFFF)
    return f'<c r="{ref}" t="inlineStr" s="{style}"><is><t xml:space="preserve">{escape(value)}</t></is></c>'


def build_xlsx(records) -> bytes:
    rows = rows_for_excel(records)
    body = []
    for row_num, values in enumerate(rows,1):
        cells = ''.join(_inline_cell(v, f'{_col(i)}{row_num}', int(row_num == 1)) for i,v in enumerate(values,1))
        body.append(f'<row r="{row_num}" ht="{30 if row_num==1 else 34}" customHeight="1">{cells}</row>')
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
             '<cols><col min="1" max="1" width="7" customWidth="1"/>'
             '<col min="2" max="2" width="26" customWidth="1"/><col min="3" max="3" width="20" customWidth="1"/>'
             '<col min="4" max="4" width="20" customWidth="1"/><col min="5" max="6" width="48" customWidth="1"/>'
             '<col min="7" max="7" width="23" customWidth="1"/></cols>'
             f'<sheetData>{"".join(body)}</sheetData><autoFilter ref="A1:G{len(rows)}"/></worksheet>')
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
              '<fonts count="2"><font><sz val="11"/><name val="Aptos"/></font>'
              '<font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Aptos"/></font></fonts>'
              '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
              '<fill><patternFill patternType="solid"><fgColor rgb="FF1289B6"/><bgColor indexed="64"/></patternFill></fill></fills>'
              '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"><alignment vertical="center" wrapText="1"/></xf>'
              '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFill="1" applyFont="1"><alignment vertical="center" wrapText="1"/></xf></cellXfs>'
              '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
              '</styleSheet>')
    content_types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          '<sheets><sheet name="Điều chuyển" sheetId="1" r:id="rId1"/></sheets></workbook>')
    with BytesIO() as bio:
        with ZipFile(bio, 'w', compression=ZIP_DEFLATED) as z:
            z.writestr('[Content_Types].xml', content_types)
            z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
            z.writestr('xl/workbook.xml', wb)
            z.writestr('xl/_rels/workbook.xml.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
            z.writestr('xl/worksheets/sheet1.xml', sheet)
            z.writestr('xl/styles.xml',styles)
        return bio.getvalue()


# v0.6.7 (approved): the first five columns keep their order; the poster biography
# follows. Joining date and work-start date are independent columns, never filled
# from each other; a field without evidence stays empty.
EMPLOYEE_HEADERS = ['STT', 'HỌ TÊN', 'CHỨC VỤ', 'NGÀY GIA NHẬP', 'CẤP BẬC', 'NGÀY SINH', 'CHUYÊN NGÀNH',
                    'KINH NGHIỆM', 'CÔNG TÁC TẠI', 'NGÀY BẮT ĐẦU CÔNG TÁC', 'SỐ ĐIỆN THOẠI']
EMPLOYEE_KEYS = ['ho_ten', 'chuc_vu', 'ngay_gia_nhap', 'cap_bac', 'ngay_sinh', 'chuyen_nganh', 'kinh_nghiem',
                 'cong_trinh_hien_tai', 'ngay_bat_dau_cong_tac', 'so_dien_thoai']
LEGACY_EMPLOYEE_HEADERS = EMPLOYEE_HEADERS[:5]  # v0.6.6 and older
# Stored with each immutable export snapshot: which layout the file was built with.
WORKSPACE_FORMAT = 'workspace-xlsx-8-9-11-9'
APPOINTMENT_HEADERS = ['STT', 'HỌ TÊN', 'CHỨC VỤ CŨ', 'CHỨC VỤ MỚI', 'CẤP BẬC',
                       'NGÀY KÝ', 'NGÀY HIỆU LỰC', 'SỐ ĐIỆN THOẠI']
# Kiêm nhiệm: current role/project and concurrent role/project side by side.
CONCURRENT_HEADERS = ['STT', 'HỌ TÊN', 'CHỨC VỤ HIỆN TẠI', 'CÔNG TRÌNH HIỆN TẠI', 'CHỨC VỤ KIÊM NHIỆM',
                      'CÔNG TRÌNH KIÊM NHIỆM', 'NGÀY HIỆU LỰC', 'SỐ ĐIỆN THOẠI', 'EMAIL']
CONCURRENT_KEYS = ['ho_ten', 'chuc_vu', 'cong_trinh_hien_tai', 'chuc_vu_kiem_nhiem',
                   'cong_trinh_kiem_nhiem', 'ngay_hieu_luc', 'so_dien_thoai', 'email']
# New sheets are appended: existing sheet order and indices never change.
WORKSPACE_SHEETS = ('Bổ nhiệm', 'Điều chuyển', 'Nhân viên mới', 'Kiêm nhiệm')


def _excel_date(value, ref):
    try:
        value = value if isinstance(value, date) else date.fromisoformat(value)
    except (TypeError, ValueError):
        return _inline_cell(value or '', ref)
    serial = (value - date(1899, 12, 30)).days
    if 0 < serial <= 60:  # Excel's historical, fictitious 1900 leap day.
        serial -= 1
    return f'<c r="{ref}" s="2" t="n"><v>{serial}</v></c>'


def _workspace_sheet(headers, keys, records, widths):
    prefix = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">')
    columns = ''.join(f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>' for i, width in enumerate(widths, 1))
    body = ['<row r="1" ht="32" customHeight="1">' + ''.join(_inline_cell(value, f'{_col(i)}1', 1) for i, value in enumerate(headers, 1)) + '</row>']
    for row_number, record in enumerate(records, 2):
        cells = [f'<c r="A{row_number}" t="n"><v>{row_number-1}</v></c>']
        for column, key in enumerate(keys, 2):
            ref, value = f'{_col(column)}{row_number}', record.get(key)
            if key == 'cap_bac' and value:
                value = 'Cấp ' + value
            cells.append(_excel_date(value, ref) if key.startswith('ngay_') else _inline_cell(value or '', ref))
        # Let Excel auto-size wrapped rows instead of fixing a clipping height.
        body.append(f'<row r="{row_number}">' + ''.join(cells) + '</row>')
    return (prefix + '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            + '<cols>' + columns + '</cols><sheetData>' + ''.join(body) + '</sheetData>'
            + f'<autoFilter ref="A1:{_col(len(headers))}{len(records)+1}"/></worksheet>')


EXPORT_REASONS = {
    'REVOKED': 'Đã thu hồi',
    'CLASSIFICATION_REVIEW': 'Chưa xác nhận loại tài liệu',
    'OCR_REVIEW': 'Chưa kiểm tra/lưu thông tin',
    'GRADE_REVIEW': 'Chưa xác nhận cấp bậc',
    'MISSING_FIELDS': 'Thiếu trường bắt buộc hoặc cấp bậc',
}


def export_exclusion(record):
    """Return None when the record goes to the workbook, else a reason code.

    Single source of truth for the workbook and the export summary shown in
    the UI, so excluded records are reported instead of silently dropped.
    """
    from app.appointment_extractor import REQUIRED
    from app.concurrent_extractor import REQUIRED as CONCURRENT_REQUIRED
    from app.document_classifier import APPOINTMENT, CONCURRENT, NEW_EMPLOYEE, SUPPORTED_TYPES
    from app.employee_grade import GRADE_CODES
    kind = record.get('document_type')
    if record.get('revoked_at'):
        return 'REVOKED'
    if kind not in SUPPORTED_TYPES or record.get('classification_status') != 'CONFIRMED':
        return 'CLASSIFICATION_REVIEW'
    if kind == NEW_EMPLOYEE and (record.get('grade_status') != 'CONFIRMED' or record.get('cap_bac') not in GRADE_CODES):
        return 'GRADE_REVIEW'
    if record.get('status') not in ('SUCCESS', 'VERIFIED'):
        return 'OCR_REVIEW'
    if kind == APPOINTMENT and (record.get('cap_bac') not in GRADE_CODES or not all(record.get(key) for key in REQUIRED)):
        return 'MISSING_FIELDS'
    if kind == CONCURRENT and not all(record.get(key) for key in CONCURRENT_REQUIRED):
        return 'MISSING_FIELDS'
    return None


def export_summary(records):
    from app.document_classifier import APPOINTMENT, CONCURRENT, TRANSFER, NEW_EMPLOYEE, UNKNOWN
    summary = {kind: {'exported': 0, 'excluded': 0, 'reasons': {}} for kind in (TRANSFER, NEW_EMPLOYEE, APPOINTMENT, CONCURRENT, UNKNOWN)}
    for record in records:
        kind = record.get('document_type')
        entry = summary.get(kind, summary[UNKNOWN])
        reason = export_exclusion(record)
        if reason is None:
            entry['exported'] += 1
        elif reason != 'REVOKED':
            entry['excluded'] += 1
            entry['reasons'][reason] = entry['reasons'].get(reason, 0) + 1
    return summary


def build_workspace_xlsx(records) -> bytes:
    """Exactly three sheets. The legacy build_xlsx helper stays compatible.

    This is the public workspace export, with true Excel dates. Text is
    inlineStr, so OCR cannot inject formulas.
    """
    from app.appointment_extractor import FIELDS as APPOINTMENT_KEYS
    from app.document_classifier import APPOINTMENT, CONCURRENT, TRANSFER, NEW_EMPLOYEE
    groups = {kind: [] for kind in (APPOINTMENT, TRANSFER, NEW_EMPLOYEE, CONCURRENT)}
    for record in records:
        if export_exclusion(record) is None:
            groups[record['document_type']].append(record)
    # NGÀY KÝ: the signing date when one was read or entered, else the
    # effective date. Export-time only; stored data is never backfilled.
    groups[APPOINTMENT] = [{**record, 'ngay_ky': record.get('ngay_ky') or record.get('ngay_hieu_luc')}
                           for record in groups[APPOINTMENT]]
    sheets = [
        _workspace_sheet(APPOINTMENT_HEADERS, APPOINTMENT_KEYS, groups[APPOINTMENT], [7, 28, 35, 35, 13, 18, 18, 20]),
        _workspace_sheet(TRANSFER_HEADERS, TRANSFER_KEYS, groups[TRANSFER], [7, 28, 24, 44, 24, 44, 18, 20, 32]),
        _workspace_sheet(EMPLOYEE_HEADERS, EMPLOYEE_KEYS, groups[NEW_EMPLOYEE], [7, 30, 38, 22, 14, 16, 30, 18, 44, 22, 20]),
        _workspace_sheet(CONCURRENT_HEADERS, CONCURRENT_KEYS, groups[CONCURRENT], [7, 28, 26, 44, 26, 44, 18, 20, 32]),
    ]
    main_ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    relation_ns = 'http://schemas.openxmlformats.org/package/2006/relationships'
    content = ('<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + ''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, len(sheets) + 1)) + '</Types>')
    # Open on the first sheet that has rows: an empty first sheet looked like an
    # empty export while the data sat on a later tab.
    counts = [len(groups[APPOINTMENT]), len(groups[TRANSFER]), len(groups[NEW_EMPLOYEE]), len(groups[CONCURRENT])]
    active = next((i for i, n in enumerate(counts) if n), 0)
    sheets = [sheet.replace('<sheetView workbookViewId="0">', '<sheetView tabSelected="1" workbookViewId="0">', 1) if i == active else sheet
              for i, sheet in enumerate(sheets)]
    workbook = (f'<workbook xmlns="{main_ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                f'<bookViews><workbookView activeTab="{active}"/></bookViews><sheets>') + ''.join(
        f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>' for i, name in enumerate(WORKSPACE_SHEETS, 1)) + '</sheets></workbook>'
    relations = f'<Relationships xmlns="{relation_ns}">' + ''.join(
        f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1)) + f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>'
    styles = (f'<styleSheet xmlns="{main_ns}"><numFmts count="1"><numFmt numFmtId="164" formatCode="dd/mm/yyyy"/></numFmts>'
        '<fonts count="2"><font><sz val="11"/><name val="Aptos"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Aptos"/></font></fonts>'
        '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF0B779E"/></patternFill></fill></fills>'
        '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"><alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0"><alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"><alignment vertical="center"/></xf></cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
    with BytesIO() as stream:
        with ZipFile(stream, 'w', compression=ZIP_DEFLATED) as archive:
            archive.writestr('[Content_Types].xml', content)
            archive.writestr('_rels/.rels', f'<Relationships xmlns="{relation_ns}"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
            archive.writestr('xl/workbook.xml', workbook)
            archive.writestr('xl/_rels/workbook.xml.rels', relations)
            archive.writestr('xl/styles.xml', styles)
            for i, sheet in enumerate(sheets, 1):
                archive.writestr(f'xl/worksheets/sheet{i}.xml', sheet)
        return stream.getvalue()
