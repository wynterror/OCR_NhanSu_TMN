"""Bounded welcome-only ROI OCR and spatial field evidence. No DB or files."""
from time import perf_counter
from difflib import SequenceMatcher
import re
import unicodedata
from pathlib import Path
import os
import shlex
from PIL import Image,ImageOps,ImageChops
import pytesseract
from pytesseract import Output
from app.ocr import configure_tesseract
from app.document_classifier import fold
from app.employee_region import detect_employee_info_regions,anchor_region,contained,spatial_lines
from app.new_employee_extractor import extract_new_employee,_display_name,_display_position,EmployeeOutput,JOIN,accent_fold
from app.employee_candidates import choose_candidates,confidence,POLICY
from app.employee_prominent import read_prominent_pair
from app.employee_profile import extract_profile,FIELDS as PROFILE_FIELDS

VERSION='employee-spatial-v4'
NEXT_FIELD=re.compile(r'^(?:ngay sinh|sinh ngay|ngay tao|chuyen nganh|kinh nghiem|cong trinh|cong tac tai|so dien thoai|sdt|dien thoai|phone|tel|email)\s*:',re.I)
INLINE_FIELD=re.compile(r'\b(?:chuc vu|ho ten|ngay gia nhap|ngay sinh|sinh ngay|ngay tao|so dien thoai|sdt|dien thoai|phone|tel|email)\s*[:：]',re.I)


def model_argument(directory):
    path=directory.resolve().as_posix()
    if os.name!='nt':return shlex.quote(path)
    # pytesseract uses shlex(posix=False) on Windows, which retains quote
    # characters. Use an unquoted short path; never pass literal quotes as part
    # of a tessdata directory or mutate the process-wide TESSDATA_PREFIX.
    if any(c.isspace() for c in path):
        import ctypes
        function=ctypes.windll.kernel32.GetShortPathNameW
        function.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p,ctypes.c_uint]
        buffer=ctypes.create_unicode_buffer(32768)
        length=function(str(directory.resolve()),buffer,len(buffer))
        if not length or length>=len(buffer):raise RuntimeError('Model path needs a whitespace-free Windows alias')
        path=Path(buffer.value).as_posix()
        if any(c.isspace() for c in path):raise RuntimeError('Use a whitespace-free OCR model directory on Windows')
    return path


def anchor(text):
    """Tolerate OCR label errors, never infer a person's name or job words."""
    clean=text.lstrip(' _|.,;»>\"\u2018\u201c')
    match=re.match(r'([^:：]{1,15})[:：]\s*(.*)',clean)
    if not match:return None,None
    label=fold(match[1]).replace(' ','')
    if label in ('anh','chi','hoten'):return 'ho_ten',match[2]
    if SequenceMatcher(None,label,'chucvu').ratio()>=.7:return 'chuc_vu',match[2]
    return None,None


def spatial_candidates(words,region,source,*,language=None,profile=None,roi_bbox=None,mode=None,psm=None):
    roi_bbox=roi_bbox or region.bbox
    selected=[w for w in words if contained(w,region.bbox) and contained(w,roi_bbox)]
    lines=spatial_lines(selected);result=[]
    for index,line in enumerate(lines):
        key,value=anchor(' '.join(w['text'] for w in line))
        if not key:continue
        following_label=INLINE_FIELD.search(accent_fold(value))
        if following_label:value=value[:following_label.start()].rstrip(' ,;')
        taken=list(line);parts=[value] if value else [];line_count=1
        previous=line
        for next_line in lines[index+1:]:
            if following_label:break
            next_text=' '.join(w['text'] for w in next_line)
            if anchor(next_text)[0] or JOIN.search(fold(next_text)) or NEXT_FIELD.match(accent_fold(next_text)):break
            gap=min(w['top'] for w in next_line)-max(w['top']+w['height'] for w in previous)
            height=max(w['height'] for w in previous)
            if gap>height*1.4 or (key=='ho_ten' and len(parts)>=2):break
            parts.append(' '.join(w['text'] for w in next_line));taken+=next_line;previous=next_line;line_count+=1
        value=' '.join(parts).strip(' _|.;,:')
        if not value or len(value)>250:continue
        if key=='ho_ten' and (len(value.split())<2 or re.search(r'\d',value)):continue
        invalid=key=='chuc_vu' and bool(re.search(r'\b\d+[a-zA-Z]+\b',value))
        measured=[confidence(w.get('confidence')) for w in taken]
        known=[v for v in measured if v is not None]
        box=[min(w['left'] for w in taken),min(w['top'] for w in taken),max(w['left']+w['width'] for w in taken),max(w['top']+w['height'] for w in taken)]
        result.append({'field':key,'value':value if invalid else _display_name(value) if key=='ho_ten' else _display_position(value),'source':source,'ocr_language':language,'model_profile':profile,'bbox':box,'source_bbox':box,'roi_bbox':roi_bbox,
            'ocr_config':{'language':language,'profile':profile,'preprocessing':mode,'psm':psm,'oem':1},
            'extraction_method':'labelled_spatial_lines','validation_reason':'mixed_digits_and_letters' if invalid else 'anchored_tokens_inside_crop',
            'ocr_confidence':sum(known)/len(known) if known else None,'minimum_token_confidence':min(known) if known else None,'confidence_complete':all(v is not None for v in measured),'line_count':line_count,'anchor_match':True,'region_verified':region.is_verified,'validation_status':'AMBIGUOUS_ALPHANUMERIC' if invalid else 'VALID','boundary':'inside_region'})
    return result


def prefer_verified_crop(candidates):
    """Full-page OCR is a fallback once independent cropped reads agree."""
    cropped = [c for c in candidates if c['source'] != 'general_spatial']
    _, review = choose_candidates(cropped)
    trusted = {field for field in review if not review[field] and len({
        c['source'] for c in cropped if c['field'] == field and c['region_verified']
    }) >= 2}
    return [c for c in candidates if c['source'] != 'general_spatial' or c['field'] not in trusted]


def read_roi(image,bbox,*,mode='white',language='vie+eng',psm=6,timeout=5,profile='employee'):
    configure_tesseract()
    crop=image.crop(bbox)
    try:
        if mode=='white':
            hsv=crop.convert('HSV');h,s,v=hsv.split()
            mask=ImageChops.multiply(s.point(lambda x:255 if x<65 else 0),v.point(lambda x:255 if x>190 else 0))
            prepared=ImageOps.invert(mask)
            for obj in (hsv,h,s,v,mask):obj.close()
        elif mode in ('blue_on_yellow','blue_on_yellow_native','blue_on_yellow_contrast'):
            # Preserve blue strokes and diacritics against yellow fill.
            with crop.convert('RGB') as rgb, rgb.getchannel('R') as red, rgb.getchannel('B') as blue:
                with ImageChops.subtract(blue,red) as blue_dominance:
                    if mode=='blue_on_yellow_contrast':
                        with ImageOps.invert(blue_dominance) as inverted:
                            prepared=ImageOps.autocontrast(inverted)
                    else:
                        prepared=blue_dominance.point(lambda value: 0 if value >= 40 else 255)
        elif mode in ('red_core','red_core_2x'):
            # Cyan glow on dark posters has less red than the letter strokes.
            with crop.convert('RGB') as rgb, rgb.getchannel('R') as red:
                prepared=red.point(lambda value: 0 if value >= 180 else 255)
        else:prepared=ImageOps.invert(ImageOps.grayscale(crop))
        # Condensed poster fonts: measured horizontal decondensing, bounded pixels.
        stretch=1 if mode in ('red_core','red_core_2x','blue_on_yellow','blue_on_yellow_native') else 1.5
        target_scale={'red_core':1,'red_core_2x':2,'blue_on_yellow':2,'blue_on_yellow_native':1,'blue_on_yellow_contrast':2}.get(mode,3)
        sy=min(target_scale,(6_000_000/(prepared.width*prepared.height*stretch))**.5);sx=sy*stretch
        scaled=prepared.resize((max(1,round(prepared.width*sx)),max(1,round(prepared.height*sy))),Image.Resampling.LANCZOS);prepared.close()
        padded=ImageOps.expand(scaled,16,fill='white');scaled.close()
        models=Path(__file__).resolve().parents[1]/'ocr_models'/profile
        if profile=='employee':models=Path(os.getenv('EMPLOYEE_TESSDATA_DIR',str(models)))
        config=f'--oem 1 --psm {psm}'
        if models.is_dir():config+=' --tessdata-dir '+model_argument(models)
        try:data=pytesseract.image_to_data(padded,lang=language,config=config,output_type=Output.DICT,timeout=timeout)
        finally:padded.close()
        words=[]
        for i,value in enumerate(data['text']):
            if not str(value).strip():continue
            left=bbox[0]+(data['left'][i]-16)/sx
            top=bbox[1]+(data['top'][i]-16)/sy
            width,height=data['width'][i]/sx,data['height'][i]/sy
            # Tesseract estimates can extend slightly into synthetic padding.
            # Only physical pixels from the crop count toward spatial evidence.
            word={'left':left,'top':top,'width':width,'height':height}
            if not contained(word,bbox,minimum=.9):continue
            clipped_left,clipped_top=max(left,bbox[0]),max(top,bbox[1])
            words.append({'text':unicodedata.normalize('NFC',str(value).strip()),'confidence':confidence(data['conf'][i]),
                'left':clipped_left,'top':clipped_top,
                'width':min(left+width,bbox[2])-clipped_left,'height':min(top+height,bbox[3])-clipped_top})
        return words
    finally:crop.close()


def extract_employee_image(image,general):
    started=perf_counter();deadline=started+20;calls=0;candidates=[];errors=[]
    scale=getattr(general,'scale',1)
    words=[{**w,**{k:w[k]/scale for k in ('left','top','width','height')}} for w in getattr(general,'words',[]) if all(k in w for k in ('left','top','width','height'))]
    proposals=detect_employee_info_regions(image)
    if not proposals:
        proposals=detect_employee_info_regions(image,yellow_fill=True)
    recovered_outline=False
    if not proposals:
        proposals=detect_employee_info_regions(image,pale_border=True)
        recovered_outline=bool(proposals)
    if len(proposals)>1:
        anchored=[r for r in proposals if {c['field'] for c in spatial_candidates(words,r,'general_spatial')}=={'ho_ten','chuc_vu'}]
        region=anchored[0] if len(anchored)==1 else None
    else:region=proposals[0] if proposals else anchor_region(words,image.size)
    dates=extract_new_employee(general.text)  # Date context only; field quality is evaluated spatially below.
    def run(box,mode,lang,psm=6,profile='employee'):
        nonlocal calls
        if calls>=6 or perf_counter()>=deadline:return []
        calls+=1
        try:return read_roi(image,box,mode=mode,language=lang,psm=psm,profile=profile,timeout=max(.1,min(5,deadline-perf_counter())))
        except Exception:errors.append('OCR vùng thông tin chưa hoàn tất; cần kiểm tra.');return []
    if region:
        outlined=region.detection_method in ('yellow_border','yellow_fill_white_border')
        yellow_fill=region.detection_method=='yellow_fill_white_border'
        mode='blue_on_yellow' if yellow_fill else 'white'
        collected=[]
        for lang in ('vie+eng','vie'):
            box_words=run(region.bbox,mode,lang)
            provisional=spatial_candidates(box_words,region,'employee_info_roi:'+mode+':'+lang,language=lang,profile='employee',mode=mode,psm=6)
            collected+=provisional
        keys={c['field'] for c in collected}
        region.is_verified=outlined and keys=={'ho_ten','chuc_vu'}
        for c in collected:c['region_verified']=region.is_verified
        candidates+=collected
        candidates+=spatial_candidates(words,region,'general_spatial',language=getattr(general,'language',None),profile='general',mode='full_image',psm=getattr(general,'psm',None))
        chosen,review=choose_candidates(candidates)
        if any(review.values()):
            # A second measured model, not another full-poster OCR. The exact
            # model files are identical on both OSes and bounded by the budget.
            retry_mode='blue_on_yellow_native' if yellow_fill else 'white'
            extra=spatial_candidates(run(region.bbox,retry_mode,'vie',profile='fast'),region,'employee_info_roi:'+retry_mode+':vie:fast',language='vie',profile='fast',mode=retry_mode,psm=6)
            collected+=extra;candidates+=extra
            keys={c['field'] for c in collected}
            region.is_verified=outlined and keys=={'ho_ten','chuc_vu'}
            for c in candidates:c['region_verified']=region.is_verified
            chosen,review=choose_candidates(candidates)
        # A bounded field retry uses only its known line extent inside the box.
        for key in ('ho_ten','chuc_vu'):
            matching=[c for c in collected if c['field']==key]
            if not matching or not review[key]:continue
            l,t,r,b=matching[0]['bbox'];pad=max(2,round((b-t)*.12))
            box=(max(region.bbox[0],int(l)-pad),max(region.bbox[1],int(t)-pad),min(region.bbox[2],int(r)+pad),min(region.bbox[3],int(b)+pad))
            psm=7 if matching[0].get('line_count',1)==1 else 6
            line_mode='blue_on_yellow_contrast' if yellow_fill else 'gray'
            lang,profile=('vie','fast') if yellow_fill else ('vie+eng','employee')
            candidates+=spatial_candidates(run(box,line_mode,lang,psm,profile),region,'field_line:'+key,language=lang,profile=profile,roi_bbox=box,mode=line_mode,psm=psm)
    if region and region.is_verified:
        candidates=prefer_verified_crop(candidates)
    field_evidence={}
    field_boxes={}
    fields,reviews=choose_candidates(candidates,evidence=field_evidence)
    if not any(fields.values()):
        prominent, observed, accepted, field_boxes = read_prominent_pair(image,words,run)
        if prominent:
            region=prominent
            candidates=observed
            fields,reviews=choose_candidates(candidates,evidence=field_evidence)
            for field,trusted in accepted.items():
                if not trusted:
                    fields[field]=None
                    reviews[field]=True
                    field_evidence[field]['selected_candidate_reason']='insufficient_prominent_consensus'
    if recovered_outline and region and region.detection_method=='yellow_border' and fields['ho_ten']:
        # Four edges recover the boundary, but this fallback's two default
        # reads share one mask/model and can agree on a lost Vietnamese mark.
        reviews['ho_ten']=True
        field_evidence['ho_ten']['selected_candidate_reason']='pale_outline_name_preview_needs_review'
    # Date retains the general extractor. Retry only a detected joining-anchor
    # line when its date was invalid/missing; never a birthday/whole-image retry.
    joining=dates.fields['ngay_gia_nhap']
    if not joining:
        for line in spatial_lines(words):
            text=fold(' '.join(w['text'] for w in line))
            if 'ngay gia nhap' not in text:continue
            h=max(w['height'] for w in line);box=(max(0,int(min(w['left'] for w in line)-h*.1)),max(0,int(min(w['top'] for w in line)-h*.2)),min(image.width,int(max(w['left']+w['width'] for w in line)+h*.1)),min(image.height,int(max(w['top']+w['height'] for w in line)+h*.2)))
            text=' '.join(w['text'] for w in run(box,'gray','vie+eng',7))
            joining=extract_new_employee(text).fields['ngay_gia_nhap'];break
    fields['ngay_gia_nhap']=joining
    # Biography fields: label-anchored on full-page lines, confirmed by two bounded
    # line re-reads (own budget; never changes name/title/joining-date evidence).
    profile_started=perf_counter()
    def read_line(box,lang,mode):
        if perf_counter()-profile_started>8:raise TimeoutError('profile budget')
        return ' '.join(w['text'] for w in read_roi(image,box,mode=mode,language=lang,psm=7,timeout=3))
    profile,profile_review,profile_warnings,profile_evidence=extract_profile(spatial_lines(words),image=image,read_line=read_line)
    fields.update(profile)
    warnings=errors+['Cần đối chiếu '+{'ho_ten':'họ tên','chuc_vu':'chức vụ'}[key]+' với ảnh gốc.' for key in reviews if reviews[key]]+profile_warnings
    if not region or not region.is_verified:warnings.append('Ranh giới khung thông tin chưa đủ tin cậy; cần kiểm tra.')
    if not joining:warnings.append('Ngày gia nhập chưa rõ. Hãy nhập ngày theo nguồn chính thức.')
    # Biography fields are optional (absent on many posters); only the three core fields gate SUCCESS.
    status='REVIEW' if warnings or not all(fields[k] for k in ('ho_ten','chuc_vu','ngay_gia_nhap')) else 'SUCCESS'
    source='\n'.join(label+': '+str(fields[key] or '') for key,label in [('ho_ten','Họ tên'),('chuc_vu','Chức vụ'),('ngay_gia_nhap','Ngày gia nhập'),
        ('ngay_sinh','Ngày sinh'),('chuyen_nganh','Chuyên ngành'),('kinh_nghiem','Kinh nghiệm'),('cong_trinh_hien_tai','Công tác tại'),
        ('ngay_bat_dau_cong_tac','Từ ngày'),('so_dien_thoai','Thông tin liên hệ')])
    evidence={'version':VERSION,'selection_policy':POLICY,'region':region.to_dict() if region else None,'candidates':candidates,'field_evidence':field_evidence,'field_boxes':field_boxes,'field_review':{**reviews,'ngay_gia_nhap':not bool(joining),**profile_review},'profile':profile_evidence,'roi_ocr_passes':calls+profile_evidence['line_ocr_passes'],'roi_ms':round((perf_counter()-started)*1000,3),'budget_seconds':20,'max_roi_passes':6}
    return EmployeeOutput(fields,warnings,status,source),evidence
