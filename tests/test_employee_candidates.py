import itertools
import math
import pytest
from app.employee_candidates import choose_candidates,confidence


def candidate(value='Kỹ sư QS',**extra):
    return dict(field='chuc_vu',value=value,bbox=[10,20,300,60],anchor_match=True,
        boundary='inside_region',region_verified=True,validation_status='VALID',
        source='roi-A',ocr_confidence=95,minimum_token_confidence=90,**extra)


@pytest.mark.parametrize('value',[None,-1,-5,101,float('nan'),float('inf'),float('-inf'),'invalid','',True,False,{},[]])
def test_invalid_confidence_is_unknown_not_a_number_or_exception(value):
    assert confidence(value) is None
    poor=candidate('Kỹ sư Q5');poor.update(ocr_confidence=value,minimum_token_confidence=value,source='employee_info_roi:white:vie')
    good=candidate();good['source']='field_line:eng'
    fields,reviews=choose_candidates([poor,good])
    assert fields['chuc_vu']=='Kỹ sư QS' and reviews['chuc_vu']


@pytest.mark.parametrize('value',[0,'0','0.0'])
def test_zero_is_retained_but_cannot_win_from_language_preference(value):
    assert confidence(value)==0
    poor=candidate('Kỹ sư Q5');poor.update(ocr_confidence=value,minimum_token_confidence=value,source='employee_info_roi:white:vie')
    fields,_=choose_candidates([poor,candidate()])
    assert fields['chuc_vu']=='Kỹ sư QS'


@pytest.mark.parametrize('value',[95,95.0,'95','95.0'])
def test_valid_numeric_confidence_contract(value):assert confidence(value)==95


def test_language_and_source_names_never_determine_winner():
    weak=candidate('Kỹ sư Q5');weak.update(ocr_confidence=20,minimum_token_confidence=15)
    strong=candidate()
    for source_a,source_b in itertools.permutations(['native:vie','fallback:eng','general_spatial','field_line'],2):
        weak['source']=source_a;strong['source']=source_b
        assert choose_candidates([weak,strong])[0]['chuc_vu']=='Kỹ sư QS'


def test_same_base_accent_preview_is_one_observed_field_and_review():
    plain=candidate('Ky su QS');marked=candidate('Kỹ sư QS')
    plain['source']='pass1';marked.update(source='pass2',ocr_confidence=83,minimum_token_confidence=57)
    for items in itertools.permutations([plain,marked]):
        fields,reviews=choose_candidates(items)
        assert fields['chuc_vu']=='Kỹ sư QS' and reviews['chuc_vu']


def test_different_phrases_are_never_merged_word_by_word():
    first=candidate('Kỹ sư QA - QC');second=candidate('Chuyên viên QS')
    second.update(source='pass2',ocr_confidence=80,minimum_token_confidence=72)
    fields,reviews=choose_candidates([first,second])
    assert fields['chuc_vu'] in (first['value'],second['value']) and reviews['chuc_vu']


@pytest.mark.parametrize('changes',[{'boundary':'outside_region'},{'anchor_match':False},{'bbox':None},{'bbox':[0,0,float('nan'),20]},{'bbox':[10,10,1,20]},{'bbox':[-1,0,10,20]}])
def test_spatial_provenance_is_required_even_for_confidence_100(changes):
    leaked=candidate('Lời chào bên ngoài');leaked.update(changes,ocr_confidence=100)
    fields,reviews=choose_candidates([leaked])
    assert fields['chuc_vu'] is None and reviews['chuc_vu']


def test_unknown_only_candidate_remains_review():
    only=candidate();only.update(ocr_confidence=None,minimum_token_confidence=None)
    fields,reviews=choose_candidates([only])
    assert fields['chuc_vu']==only['value'] and reviews['chuc_vu']


def test_repeated_weak_fallback_cannot_outvote_strong_region():
    strong=candidate();weak=[]
    for i in range(10):
        c=candidate('Kỹ sư QS nội dung ngoài');c.update(source=f'weak{i}',ocr_confidence=15,minimum_token_confidence=10)
        weak.append(c)
    assert choose_candidates([*weak,strong])[0]['chuc_vu']=='Kỹ sư QS'


def test_missing_word_confidence_cannot_be_hidden_by_average():
    c=candidate();c.update(confidence_complete=False,ocr_confidence=99)
    assert choose_candidates([c])[1]['chuc_vu']


def test_language_diversity_is_symmetric_not_a_specific_language_preference():
    first=candidate('Kỹ sư QS');second=candidate('Kỹ sư QS');other=candidate('Kỹ sư Q5')
    first.update(source='one',ocr_language='A');second.update(source='two',ocr_language='B')
    other.update(source='three',ocr_language='A')
    result=choose_candidates([first,second,other])
    first['ocr_language']='English';second['ocr_language']='Vietnamese';other['ocr_language']='English'
    assert choose_candidates([other,second,first])==result


@pytest.mark.parametrize('bad',[None,-1,'invalid',float('nan'),float('inf')])
def test_unknown_word_confidence_does_not_crash_spatial_extraction(bad):
    from tests.test_employee_spatial import words
    from app.employee_region import EmployeeRegion
    from app.employee_roi_ocr import spatial_candidates
    tokens=words('CHỨC VỤ: KỸ SƯ QS',10,10);tokens[-1]['confidence']=bad
    c=spatial_candidates(tokens,EmployeeRegion((0,0,600,100),'yellow_border',1,True),'roi')
    assert c[0]['confidence_complete'] is False and choose_candidates(c)[1]['chuc_vu']


def test_candidate_box_must_fit_recorded_crop_and_evidence_has_no_field_text():
    leaked = {**candidate('Nhiễu ngoài khung'), 'bbox':[10, 20, 120, 45], 'roi_bbox':[0, 0, 100, 80]}
    valid = {**candidate(ocr_config={'language':'vie','psm':7}, extraction_method='labelled_spatial_lines'),
             'bbox':[10, 20, 60, 45], 'roi_bbox':[0, 0, 100, 80]}
    evidence = {}
    fields, review = choose_candidates([leaked, valid], evidence=evidence)
    assert fields['chuc_vu'] == valid['value'] and review['chuc_vu']
    assert evidence['chuc_vu']['roi_bbox'] == valid['roi_bbox']
    assert evidence['chuc_vu']['source_bbox'] == valid['bbox']
    assert 'value' not in evidence['chuc_vu']
