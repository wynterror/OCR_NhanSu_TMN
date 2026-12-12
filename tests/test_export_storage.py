from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from PIL import Image
import pytest
from openpyxl import load_workbook
from app.excel import build_xlsx, rows_for_excel
from app.storage import validate_image, InvalidImage


def test_excel_export_keeps_leading_zero():
    values=[{'ho_ten':'Nguyễn Văn An','chuc_vu':'Chỉ huy phó','so_dien_thoai':'0901234567','cong_trinh_hien_tai':'A','cong_trinh_dieu_chuyen':'B','ngay_dieu_chuyen':'2026-11-23'}]
    rows=rows_for_excel(values)
    assert rows[1][3]=='0901234567'
    assert rows[1][6]=='23/11/2026'
    data=build_xlsx(values)
    with ZipFile(BytesIO(data)) as z:
        assert z.testzip() is None
        xml=z.read('xl/worksheets/sheet1.xml').decode()
        assert '0901234567' in xml and 'Nguyễn Văn An' in xml
        assert 't="inlineStr"' in xml
        ET.fromstring(xml)


def test_excel_escaping_dangerous_formula():
    data=build_xlsx([{'ho_ten':'=2+2 & <xml>'}])
    with ZipFile(BytesIO(data)) as z:
        s=z.read('xl/worksheets/sheet1.xml').decode()
        assert '=2+2 &amp; &lt;xml&gt;' in s
        assert '<f>' not in s


def test_image_validated():
    im=Image.new('RGB',(120,80),'white'); b=BytesIO(); im.save(b,format='PNG')
    image,mime,suffix=validate_image(b.getvalue())
    assert image.size == (120,80) and mime=='image/png' and suffix=='.png'


def test_reject_nonimage():
    with pytest.raises(InvalidImage):
        validate_image(b'totally not an image')


@pytest.mark.parametrize('phone', ['0901234567', '+84901234567', None])
def test_xlsx_seven_columns_no_email_and_empty_field_alignment(phone):
    record = {'ho_ten': 'Dữ liệu giả lập', 'so_dien_thoai': phone,
              'cong_trinh_dieu_chuyen': 'Dự án kiểm thử', 'ngay_dieu_chuyen': '2026-11-20',
              'email': 'excluded@example.invalid'}
    book = load_workbook(BytesIO(build_xlsx([record])))
    sheet = book.active
    assert sheet.max_column == 7
    assert list(next(sheet.values)) == ['STT', 'HỌ TÊN', 'CHỨC VỤ', 'SỐ ĐIỆN THOẠI',
                                      'CÔNG TRÌNH HIỆN TẠI', 'CÔNG TRÌNH ĐIỀU CHUYỂN', 'NGÀY ĐIỀU CHUYỂN']
    values = list(sheet.values)[1]
    assert values[3] == phone if phone else values[3] in ('', None)
    if phone:
        assert sheet['D2'].data_type == 's'
    assert values[2] in ('', None) and values[4] in ('', None)
    assert values[5] == 'Dự án kiểm thử'
    assert values[6] == '20/11/2026'
    assert '@' not in repr(list(sheet.values))
    book.close()
