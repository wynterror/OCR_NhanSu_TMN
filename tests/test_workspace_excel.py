from datetime import datetime
from io import BytesIO
from openpyxl import load_workbook
from app.excel import APPOINTMENT_HEADERS, build_workspace_xlsx, WORKSPACE_SHEETS, TRANSFER_HEADERS as HEADERS, EMPLOYEE_HEADERS


def test_three_sheets_true_dates_text_phone_and_independent_numbering():
    records=[dict(document_type='TRANSFER_DECISION',classification_status='CONFIRMED',status='SUCCESS',ho_ten='Kiểm thử A',so_dien_thoai='0901234567',ngay_dieu_chuyen='2026-11-20',
                  chuc_vu_cu='Vai trò cũ',cong_trinh_hien_tai='Nơi A',chuc_vu='Vai trò mới',cong_trinh_dieu_chuyen='Nơi B',email='a@example.invalid'),
             dict(document_type='NEW_EMPLOYEE',classification_status='CONFIRMED',status='VERIFIED',ho_ten='Kiểm thử B',chuc_vu='QA - QC',ngay_gia_nhap='2026-11-21',cap_bac='4A',grade_status='CONFIRMED')]
    book=load_workbook(BytesIO(build_workspace_xlsx(records)))
    assert book.sheetnames==list(WORKSPACE_SHEETS)
    assert list(next(book['Bổ nhiệm'].values)) == APPOINTMENT_HEADERS
    transfer,new=book['Điều chuyển'],book['Nhân viên mới']
    assert [c.value for c in transfer[1]]==HEADERS
    assert [c.value for c in new[1]]==EMPLOYEE_HEADERS
    assert transfer['A2'].value==new['A2'].value==1
    # 9 columns: STT, name, current role, current project, new role, new project, date, phone, email.
    assert [c.value for c in transfer[2]][1:6]==['Kiểm thử A','Vai trò cũ','Nơi A','Vai trò mới','Nơi B']
    assert transfer['H2'].value=='0901234567' and transfer['H2'].data_type=='s'
    assert transfer['I2'].value=='a@example.invalid' and transfer.max_column==9
    assert transfer['G2'].value==datetime(2026,11,20) and transfer['G2'].number_format=='dd/mm/yyyy'
    assert new['D2'].value==datetime(2026,11,21)
    assert new['E2'].value=='Cấp 4A' and new.max_column==11
    # Biography columns without evidence stay empty; nothing is filled from another field.
    assert all(new.cell(2, column).value in (None, '') for column in range(6, 12))
    assert transfer.freeze_panes==new.freeze_panes=='A2'
    assert transfer.auto_filter.ref=='A1:I2'
    book.close()


def test_revoked_review_unknown_and_incomplete_appointment_never_export():
    records=[dict(document_type='TRANSFER_DECISION',classification_status='CONFIRMED',status='REVIEW'),
             dict(document_type='NEW_EMPLOYEE',classification_status='CONFIRMED',status='SUCCESS',revoked_at='2026-11-21'),
             dict(document_type='UNKNOWN',classification_status='REVIEW',status='SUCCESS'),
             dict(document_type='APPOINTMENT_DECISION',classification_status='CONFIRMED',status='SUCCESS')]
    book=load_workbook(BytesIO(build_workspace_xlsx(records)))
    assert book['Bổ nhiệm'].max_row == 1
    assert book['Điều chuyển'].max_row==book['Nhân viên mới'].max_row==1


def test_untrusted_ocr_is_string_not_formula_and_empty_columns_do_not_shift():
    book=load_workbook(BytesIO(build_workspace_xlsx([dict(document_type='NEW_EMPLOYEE',classification_status='CONFIRMED',status='VERIFIED',ho_ten='=HYPERLINK("https://example.invalid")',ngay_gia_nhap='2026-11-20',cap_bac='6',grade_status='CONFIRMED')])))
    sheet=book['Nhân viên mới']
    assert sheet['B2'].data_type=='s' and sheet['C2'].value in ('',None)
    assert sheet.max_column==11 and sheet['D2'].value==datetime(2026,11,20) and sheet['E2'].value=='Cấp 6'


def test_only_confirmed_grades_export_no_legacy_backfill():
    base=dict(document_type='NEW_EMPLOYEE',classification_status='CONFIRMED',status='VERIFIED',ho_ten='Giả lập',chuc_vu='Chỉ huy trưởng',ngay_gia_nhap='2026-11-20')
    records=[base,dict(base,cap_bac='2D',grade_status='SUGGESTED'),dict(base,cap_bac='2D',grade_status='REVIEW'),dict(base,cap_bac='0',grade_status='CONFIRMED'),dict(base,cap_bac='2D',grade_status='CONFIRMED'),dict(base,cap_bac='6',grade_status='CONFIRMED',revoked_at='2026-11-27')]
    book=load_workbook(BytesIO(build_workspace_xlsx(records)))
    assert book['Nhân viên mới'].max_row==2 and book['Nhân viên mới']['E2'].value=='Cấp 2D'
    book.close()


def _active_title(data):
    book = load_workbook(BytesIO(data))
    try:
        return book.active.title
    finally:
        book.close()


def test_workbook_opens_on_first_sheet_with_rows_and_keeps_sheet_order():
    transfer = dict(document_type='TRANSFER_DECISION', classification_status='CONFIRMED', status='SUCCESS', ho_ten='Kiểm thử')
    employee = dict(document_type='NEW_EMPLOYEE', classification_status='CONFIRMED', status='VERIFIED', ho_ten='B',
                    chuc_vu='Nhân viên', ngay_gia_nhap='2026-11-20', cap_bac='5', grade_status='CONFIRMED')
    assert _active_title(build_workspace_xlsx([transfer])) == 'Điều chuyển'
    assert _active_title(build_workspace_xlsx([employee])) == 'Nhân viên mới'
    assert _active_title(build_workspace_xlsx([])) == 'Bổ nhiệm'
    book = load_workbook(BytesIO(build_workspace_xlsx([transfer, employee])))
    assert book.sheetnames == list(WORKSPACE_SHEETS) and book.active.title == 'Điều chuyển'
    assert [bool(ws.sheet_view.tabSelected) for ws in book] == [False, True, False, False]
    book.close()


def test_export_summary_reports_reasons_with_the_same_rules_as_the_workbook():
    from app.excel import export_exclusion, export_summary
    base = dict(classification_status='CONFIRMED', status='SUCCESS')
    records = [
        dict(base, document_type='TRANSFER_DECISION'),
        dict(base, document_type='TRANSFER_DECISION', status='REVIEW'),
        dict(base, document_type='NEW_EMPLOYEE', status='REVIEW', cap_bac='2D', grade_status='SUGGESTED'),
        dict(base, document_type='NEW_EMPLOYEE', status='VERIFIED', cap_bac='2D', grade_status='CONFIRMED'),
        dict(base, document_type='APPOINTMENT_DECISION'),
        dict(document_type='UNKNOWN', classification_status='REVIEW', status='REVIEW'),
        dict(base, document_type='TRANSFER_DECISION', revoked_at='2026-12-01'),
    ]
    assert [export_exclusion(r) for r in records] == [None, 'OCR_REVIEW', 'GRADE_REVIEW', None, 'MISSING_FIELDS',
                                                       'CLASSIFICATION_REVIEW', 'REVOKED']
    summary = export_summary(records)
    assert summary['TRANSFER_DECISION'] == {'exported': 1, 'excluded': 1, 'reasons': {'OCR_REVIEW': 1}}
    assert summary['NEW_EMPLOYEE'] == {'exported': 1, 'excluded': 1, 'reasons': {'GRADE_REVIEW': 1}}
    assert summary['APPOINTMENT_DECISION'] == {'exported': 0, 'excluded': 1, 'reasons': {'MISSING_FIELDS': 1}}
    assert summary['UNKNOWN']['excluded'] == 1
    book = load_workbook(BytesIO(build_workspace_xlsx(records)))
    assert book['Điều chuyển'].max_row == 2 and book['Nhân viên mới'].max_row == 2 and book['Bổ nhiệm'].max_row == 1
    book.close()


def test_appointment_signing_date_is_optional_and_falls_back_to_effective_date_on_export():
    from app.excel import export_exclusion
    base = dict(document_type='APPOINTMENT_DECISION', classification_status='CONFIRMED', status='VERIFIED',
                ho_ten='Nhân Sự Thử', chuc_vu_cu='Kỹ sư', chuc_vu_moi='Trưởng nhóm', cap_bac='3B',
                ngay_hieu_luc='2026-11-28', so_dien_thoai='0901234567')
    unread = dict(base, ngay_ky=None)
    read = dict(base, ho_ten='Nhân Sự Khác', ngay_ky='2026-11-20')
    assert export_exclusion(unread) is None and export_exclusion(read) is None
    assert export_exclusion(dict(base, ngay_ky=None, ngay_hieu_luc=None)) == 'MISSING_FIELDS'
    book = load_workbook(BytesIO(build_workspace_xlsx([unread, read])))
    sheet = book['Bổ nhiệm']
    assert sheet.max_row == 3 and sheet.max_column == 8
    assert (sheet['F2'].value, sheet['G2'].value) == (datetime(2026, 11, 28), datetime(2026, 11, 28))
    assert (sheet['F3'].value, sheet['G3'].value) == (datetime(2026, 11, 20), datetime(2026, 11, 28))
    assert sheet['F2'].number_format == 'dd/mm/yyyy'
    # The record passed in is not modified: the fallback exists only in the file.
    assert unread['ngay_ky'] is None


def test_employee_sheet_eleven_columns_order_dates_and_phone_text():
    """v0.6.7: first five columns unchanged, then the biography in the approved order."""
    record=dict(document_type='NEW_EMPLOYEE',classification_status='CONFIRMED',status='VERIFIED',grade_status='CONFIRMED',cap_bac='2D',
                ho_ten='Người Giả Lập',chuc_vu='Chỉ huy trưởng',ngay_gia_nhap=None,ngay_sinh='1987-02-20',chuyen_nganh=None,
                kinh_nghiem='',cong_trinh_hien_tai='Dự án Giả Lập - 2026',ngay_bat_dau_cong_tac='2026-11-23',so_dien_thoai='0900000000')
    full=dict(record,ngay_gia_nhap='2026-12-10',ngay_bat_dau_cong_tac=None,chuyen_nganh='Kỹ thuật Giả Lập',kinh_nghiem='11 năm',so_dien_thoai='0900 000 001')
    book=load_workbook(BytesIO(build_workspace_xlsx([record,full])))
    sheet=book['Nhân viên mới']
    assert [c.value for c in sheet[1]]==['STT','HỌ TÊN','CHỨC VỤ','NGÀY GIA NHẬP','CẤP BẬC','NGÀY SINH','CHUYÊN NGÀNH',
                                         'KINH NGHIỆM','CÔNG TÁC TẠI','NGÀY BẮT ĐẦU CÔNG TÁC','SỐ ĐIỆN THOẠI']
    assert [book[n].max_column for n in book.sheetnames]==[8,9,11,9]
    row2=[c.value for c in sheet[2]]
    # Joining date and work-start date are independent: neither fills the other.
    assert row2[3] in (None,'') and row2[9]==datetime(2026,11,23)
    assert row2[5]==datetime(1987,2,20) and row2[6] in (None,'') and row2[7] in (None,'') and row2[8]=='Dự án Giả Lập - 2026'
    row3=[c.value for c in sheet[3]]
    assert row3[3]==datetime(2026,12,10) and row3[9] in (None,'')
    for ref in ('D3','F2','J2'):
        assert sheet[ref].number_format=='dd/mm/yyyy'
    assert sheet['K2'].value=='0900000000' and sheet['K2'].data_type=='s'
    assert sheet['K3'].value=='0900 000 001' and sheet['K3'].data_type=='s'
    assert sheet.auto_filter.ref=='A1:K3' and sheet.freeze_panes=='A2'
    book.close()
