from app.parser import extract_article_1, isolate_article_1

REALISTIC = '''QUYẾT ĐỊNH: Điều 1. Điều chuyển vị trí công tác đối với ông Phan Huỳnh Quang, sinh ngày 07/12/1993, là Chỉ huy phó tại công trình Chung cư Ánh Dương Đà Nẵng – 2025, nay đến làm Chỉ huy phó tại công trình Khu hỗn hợp thương mại và dịch vụ Bãi Đất Đỏ kể từ ngày 23/11/2026. Điều 2. Các bộ phận có trách nhiệm thực hiện. Điều 3. Quyết định có hiệu lực thi hành.'''

def test_article_isolated():
    article, warnings=isolate_article_1(REALISTIC)
    assert article.startswith('Điều 1.')
    assert 'Điều 2' not in article and 'Điều 3' not in article
    assert warnings == []

def test_correct_extraction():
    result=extract_article_1(REALISTIC)
    assert result.status == 'SUCCESS'
    f=result.fields
    assert f['ho_ten']=='Phan Huỳnh Quang'
    assert f['chuc_vu']=='Chỉ huy phó'
    assert f['so_dien_thoai'] is None
    assert f['cong_trinh_hien_tai']=='Chung cư Ánh Dương Đà Nẵng – 2025'
    assert f['cong_trinh_dieu_chuyen']=='Khu hỗn hợp thương mại và dịch vụ Bãi Đất Đỏ'
    assert f['ngay_dieu_chuyen']=='2026-11-23'

def test_lone_article_1_review_but_extracts():
    src = REALISTIC.split(' Điều 2.')[0]
    result=extract_article_1(src)
    assert result.status=='REVIEW'
    assert result.fields['ho_ten']=='Phan Huỳnh Quang'
    assert any('Điều 2' in w for w in result.warnings)

def test_not_read_article_2_when_field_missing():
    text='Điều 1. Công bố quyết định cho các bộ phận. Điều 2. Ông Trần Văn B là trưởng phòng tại công trình ABC kể từ ngày 08/01/2025.'
    result=extract_article_1(text)
    assert result.fields['ho_ten'] is None
    assert result.fields['ngay_dieu_chuyen'] is None
    assert result.status=='REVIEW'

def test_missing_article_1():
    result=extract_article_1('Điều 2. Ông B sẽ đi làm.')
    assert result.article1_text=='' and result.status=='REVIEW'

def test_invalid_date():
    text=REALISTIC.replace('23/11/2026','31/02/2026')
    result=extract_article_1(text)
    assert result.fields['ngay_dieu_chuyen'] is None
    assert result.status=='REVIEW'

def test_phone_and_new_position():
    text='Điều 1. Điều chuyển công tác đối với bà Nguyễn Thị A, sinh ngày 01/02/1990, là Kỹ sư tại công trình A, nay đến làm Chỉ huy trưởng tại công trình B kể từ ngày 01/12/2026, số điện thoại 0901 234 567. Điều 2. Tổ chức thực hiện.'
    result=extract_article_1(text)
    assert result.fields['ho_ten']=='Nguyễn Thị A'
    assert result.fields['chuc_vu']=='Chỉ huy trưởng'
    assert result.fields['so_dien_thoai']=='0901234567'
    assert result.fields['ngay_dieu_chuyen']=='2026-12-01'

def test_ocr_typo_in_date_and_split_month():
    ocr = 'Điều 1. Điều chuyển công tác đối với ông Phan Huỳnh Quang, sinh ngày 07/12/1993, là Chỉ huy phó tại công trình A, nay đến làm Chỉ huy phó tại công trình Bãi Đât Đỏ kê từ ngày 23/1 1/2026.'
    result=extract_article_1(ocr)
    assert result.fields['ngay_dieu_chuyen']=='2026-11-23'
    assert result.fields['cong_trinh_dieu_chuyen']=='Bãi Đât Đỏ'


def test_missing_article_2_stops_before_article_3_and_warns():
    article_1 = REALISTIC.split(' Điều 2.')[0]
    source = article_1 + ' Điều 3. Nội dung ngoài vùng trích xuất.'
    isolated, warnings = isolate_article_1(source)
    assert isolated == article_1.removeprefix('QUYẾT ĐỊNH: ')
    assert any('Điều 2' in warning for warning in warnings)


def test_missing_article_2_requires_review_even_with_complete_fields():
    article_1 = REALISTIC.split(' Điều 2.')[0]
    result = extract_article_1(article_1 + ' Điều 3. Trách nhiệm thi hành.')
    assert result.fields == extract_article_1(REALISTIC).fields
    assert result.status == 'REVIEW'
    assert any('Điều 2' in warning for warning in result.warnings)


def test_missing_article_2_never_fills_fields_from_article_3():
    article_1 = 'Điều 1. Công bố nội dung kiểm thử.'
    # Reuse the synthetic test fixture as tempting field data outside Article 1.
    unrelated = REALISTIC.split('Điều 1. ', 1)[1].split(' Điều 2.', 1)[0]
    result = extract_article_1(article_1 + ' Điều 3. ' + unrelated)
    assert result.article1_text == article_1
    assert all(value is None for value in result.fields.values())
    assert result.status == 'REVIEW'


def test_article_2_before_article_1_is_not_its_end_boundary():
    article_1 = REALISTIC.split('Điều 1.', 1)[1].split(' Điều 2.', 1)[0]
    source = 'Điều 2. Phần không liên quan. Điều 1.' + article_1 + ' Điều 3. Kết thúc.'
    result = extract_article_1(source)
    assert result.fields == extract_article_1(REALISTIC).fields
    assert result.status == 'REVIEW'
    assert any('Điều 2' in warning for warning in result.warnings)
