from PIL import Image,ImageDraw
import pytest
from app.employee_region import EmployeeRegion,detect_employee_info_regions,contained,anchor_region
from app.employee_roi_ocr import spatial_candidates,choose_candidates


def test_yellow_fill_white_outline_requires_yellow_interior():
    with Image.new('RGB',(900,550),'#d9dbdc') as image:
        draw=ImageDraw.Draw(image)
        draw.rounded_rectangle((40,320,500,445),radius=16,fill='#edb52c',outline='white',width=4)
        draw.rounded_rectangle((520,75,890,150),radius=15,fill='#087daf',outline='white',width=4)
        regions=detect_employee_info_regions(image,yellow_fill=True)
    assert len(regions)==1 and regions[0].detection_method=='yellow_fill_white_border'
    assert 40<=regions[0].bbox[0]<regions[0].bbox[2]<=500
    assert not regions[0].is_verified


def test_independent_agreeing_crop_takes_priority_over_full_page_read():
    from app.employee_roi_ocr import prefer_verified_crop
    region=EmployeeRegion((0,0,950,130),'yellow_border',1,True)
    direct=words('CHỨC VỤ: NHÂN VIÊN GIÁM SÁT',10,60)
    broad=words('CHỨC VỤ: NHÂN VIÊN GIAM SÁT',10,60)
    candidates=(spatial_candidates(direct,region,'local1')+spatial_candidates(direct,region,'local2')
                +spatial_candidates(broad,region,'general_spatial'))
    fields,reviews=choose_candidates(prefer_verified_crop(candidates))
    assert fields['chuc_vu']=='Nhân viên giám sát' and not reviews['chuc_vu']
    fields,reviews=choose_candidates(prefer_verified_crop(candidates[1:]))
    assert reviews['chuc_vu']


def words(text,x,y,height=18):
    result=[]
    for token in text.split():
        width=len(token)*9
        result.append(dict(text=token,left=x,top=y,width=width,height=height,confidence=95));x+=width+5
    return result


@pytest.mark.parametrize('size,box', [((1000,600),(20,400,600,530)),((600,400),(80,40,500,130)),((1800,1000),(30,780,950,960))])
def test_border_resolution_and_position(size,box):
    im=Image.new('RGB',size,'#087daf');d=ImageDraw.Draw(im);d.rounded_rectangle(box,radius=15,outline='yellow',width=4)
    d.polygon([(size[0]-90,60),(size[0]-40,80),(size[0]-90,100)],fill='yellow')
    found=detect_employee_info_regions(im)
    assert len(found)==1
    x,y,r,b=found[0].bbox
    assert box[0]<=x<r<=box[2]+1 and box[1]<=y<b<=box[3]+1
    assert found[0].is_verified is False


def test_no_border_no_full_image_assumption():
    assert detect_employee_info_regions(Image.new('RGB',(600,400),'white'))==[]
    assert anchor_region(words('Chào mừng nhân sự mới',20,20),(600,400)) is None


def test_pale_outline_proposal_requires_all_four_edges():
    with Image.new('RGB',(1000,600),'#087daf') as image:
        draw=ImageDraw.Draw(image)
        draw.rounded_rectangle((75,405,555,535),radius=14,outline='#f0e98c',width=3)
        assert not detect_employee_info_regions(image)
        proposal,=detect_employee_info_regions(image,pale_border=True)
        assert proposal.detection_method=='yellow_border' and not proposal.is_verified
        assert proposal.bbox[2]<=555
        draw.rectangle((550,410,560,530),fill='#087daf')
        assert not detect_employee_info_regions(image,pale_border=True)


@pytest.mark.parametrize('greeting_y',[40,95,150])
def test_greeting_outside_box_is_rejected_even_same_height(greeting_y):
    region=EmployeeRegion((0,0,600,130),'yellow_border',1,True)
    source=words('ANH: ĐÌNH XUÂN VŨ',10,10)+words('CHỨC VỤ: NHÂN VIÊN GIÁM SÁT',10,60)
    source+=words('hòa nhập với gia đình Tân Minh Nhân',610,greeting_y)
    fields,_=choose_candidates(spatial_candidates(source,region,'employee_info_roi'))
    assert fields=={'ho_ten':'Đình Xuân Vũ','chuc_vu':'Nhân viên giám sát'}


def test_long_multiline_role_stays_in_box_and_preserves_hyphen():
    region=EmployeeRegion((0,0,900,180),'yellow_border',1,True)
    source=words('ANH: LÊ TRÙNG DƯƠNG',10,10)+words('CHỨC VỤ: CHUYÊN VIÊN CHÍNH QS -',10,55)+words('ĐẤU THẦU CƠ ĐIỆN',10,86)
    fields,_=choose_candidates(spatial_candidates(source,region,'employee_info_roi'))
    assert fields['chuc_vu']=='Chuyên viên chính QS - Đấu thầu cơ điện'


def test_crossing_edge_token_not_concatenated():
    assert not contained(dict(left=90,top=10,width=20,height=10),(0,0,100,50))
    assert not contained(dict(left=90,top=10,width=10.1,height=10),(0,0,100,50))


def test_full_image_long_candidate_never_overwrites_verified_roi():
    common=dict(field='chuc_vu',bbox=[0,0,100,50],anchor_match=True,boundary='inside_region',validation_status='VALID')
    candidates=[dict(common,value='Nhân viên giám sát',region_verified=True,source='employee_info_roi',ocr_confidence=85),dict(common,value='Nhân viên giám sát và văn bản ngoài',region_verified=False,source='general_spatial',ocr_confidence=99)]
    fields,_=choose_candidates(candidates)
    assert fields['chuc_vu']=='Nhân viên giám sát'


def test_conflicting_names_review_without_guessing_diacritics():
    common=dict(field='ho_ten',bbox=[0,0,100,50],anchor_match=True,boundary='inside_region',validation_status='VALID',region_verified=True,source='employee_info_roi')
    _,reviews=choose_candidates([dict(common,value='Đinh Xuân Vũ',ocr_confidence=90),dict(common,value='Đình Xuân Vũ',ocr_confidence=91)])
    assert reviews['ho_ten']


def test_wrapped_role_stops_at_next_field_anchor_inside_box():
    region=EmployeeRegion((0,0,900,180),'yellow_border',1,True)
    source=words('CHỨC VỤ: CHUYÊN VIÊN QA - QC',10,10)+words('Ngày sinh: 01/01/1990',10,40)
    candidates=spatial_candidates(source,region,'employee_info_roi')
    assert candidates[0]['value']=='Chuyên viên QA - QC'


def test_ambiguous_digit_in_acronym_does_not_get_guessed_and_requests_review():
    region=EmployeeRegion((0,0,900,180),'yellow_border',1,True)
    candidates=spatial_candidates(words('CHỨC VỤ: CHUYÊN VIÊN 0S',10,10),region,'employee_info_roi')
    fields,review=choose_candidates(candidates)
    assert fields['chuc_vu'] is None and review['chuc_vu']
    assert candidates[0]['validation_status']=='AMBIGUOUS_ALPHANUMERIC'
    assert '0S' in candidates[0]['value']


def test_low_confidence_token_is_not_hidden_by_high_average():
    region=EmployeeRegion((0,0,900,180),'yellow_border',1,True)
    tokens=words('CHỨC VỤ: NHÂN VIÊN GIÁM SÁT',10,10)
    tokens[-1]['confidence']=20
    _,review=choose_candidates(spatial_candidates(tokens,region,'employee_info_roi'))
    assert review['chuc_vu']


def test_small_breaks_in_yellow_stroke_and_near_image_edge():
    image=Image.new('RGB',(600,400),'#087daf');draw=ImageDraw.Draw(image)
    draw.rounded_rectangle((2,200,598,397),radius=12,outline='yellow',width=3)
    draw.rectangle((290,199,291,204),fill='#087daf')
    found=detect_employee_info_regions(image)
    assert len(found)==1
    l,t,r,b=found[0].bbox
    assert 0<=l<r<=600 and 0<=t<b<=400


def test_anchor_fallback_is_local_and_never_trusted_as_border():
    source=words('ANH: NHÂN SỰ KIỂM THỬ',20,200)+words('CHỨC VỤ: KỸ SƯ QS',20,250)
    region=anchor_region(source,(1000,700))
    assert region.detection_method=='anchor_cluster' and not region.is_verified
    fields,review=choose_candidates(spatial_candidates(source,region,'general_spatial'))
    assert fields['ho_ten'] and all(review.values())


def test_roi_timeouts_are_bounded_and_preserve_general_joining_date(monkeypatch):
    from types import SimpleNamespace
    from app import employee_roi_ocr as module
    calls=[]
    monkeypatch.setattr(module,'detect_employee_info_regions',lambda image:[EmployeeRegion((0,0,500,150),'yellow_border',1)])
    def fail(*args,**kwargs):calls.append(kwargs);raise RuntimeError('Tesseract timeout')
    monkeypatch.setattr(module,'read_roi',fail)
    general=SimpleNamespace(text='Ngày gia nhập: 20/11/2026',words=[],scale=1)
    output,evidence=module.extract_employee_image(Image.new('RGB',(600,400)),general)
    assert {k:output.fields[k] for k in ('ho_ten','chuc_vu','ngay_gia_nhap')}=={'ho_ten':None,'chuc_vu':None,'ngay_gia_nhap':'2026-11-20'}
    assert not any(output.fields[k] for k in ('ngay_sinh','chuyen_nganh','kinh_nghiem','cong_trinh_hien_tai','ngay_bat_dau_cong_tac','so_dien_thoai'))
    assert output.status=='REVIEW' and len(calls)==3
    assert evidence['roi_ocr_passes']<=evidence['max_roi_passes']


def test_multiple_unanchored_boxes_are_not_arbitrarily_verified(monkeypatch):
    from types import SimpleNamespace
    from app import employee_roi_ocr as module
    monkeypatch.setattr(module,'detect_employee_info_regions',lambda image:[EmployeeRegion((0,0,300,100),'yellow_border',1),EmployeeRegion((0,200,300,300),'yellow_border',1)])
    monkeypatch.setattr(module,'read_roi',lambda *args,**kw:pytest.fail('Ambiguous region must not be OCRed as trusted'))
    output,evidence=module.extract_employee_image(Image.new('RGB',(600,400)),SimpleNamespace(text='Ngày gia nhập: 20/11/2026',words=[],scale=1))
    assert output.status=='REVIEW' and evidence['region'] is None


def test_valid_date_never_replaced_with_birthday_on_roi_failure(monkeypatch):
    from types import SimpleNamespace
    from app import employee_roi_ocr as module
    monkeypatch.setattr(module,'detect_employee_info_regions',lambda image,**kwargs:[])
    general=SimpleNamespace(text='Ngày sinh: 01/01/1990\nNgày gia nhập: 20/11/2026',words=[],scale=1)
    output,_=module.extract_employee_image(Image.new('RGB',(600,400)),general)
    assert output.fields['ngay_gia_nhap']=='2026-11-20'


def test_inline_next_field_is_not_concatenated_into_role():
    region=EmployeeRegion((0,0,1600,180),'yellow_border',1,True)
    source=words('CHỨC VỤ: KỸ SƯ QS Email: synthetic@example.invalid',10,10)
    fields,_=choose_candidates(spatial_candidates(source,region,'employee_info_roi'))
    assert fields['chuc_vu']=='Kỹ sư QS'


def test_anchor_fallback_does_not_merge_distant_columns_at_same_height():
    source=words('ANH: NHÂN SỰ KIỂM THỬ',20,200)+words('CHỨC VỤ: KỸ SƯ QS',20,250)
    source+=words('NỘI DUNG KHÁC CỘT',650,250)
    region=anchor_region(source,(1200,800))
    fields,review=choose_candidates(spatial_candidates(source,region,'general_spatial'))
    assert fields['chuc_vu']=='Kỹ sư QS' and review['chuc_vu']


def test_native_language_preference_cannot_promote_a_zero_confidence_word():
    common=dict(field='chuc_vu',bbox=[0,0,100,50],anchor_match=True,boundary='inside_region',region_verified=True,validation_status='VALID')
    poor=dict(common,value='Nhân viên thủ khð',source='employee_info_roi:white:vie',ocr_confidence=79.2,minimum_token_confidence=0)
    clear=dict(common,value='Nhân viên thủ kho',source='field_line:chuc_vu',ocr_confidence=94.7,minimum_token_confidence=92)
    fields,reviews=choose_candidates([poor,clear])
    assert fields['chuc_vu']=='Nhân viên thủ kho' and reviews['chuc_vu']
