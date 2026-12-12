"""Language-independent ranking of complete, spatially attributed fields.

Tesseract confidence is evidence, not a calibrated probability. Selection is a
review preview when candidates disagree; never synthesize characters or words.
"""
from collections import defaultdict
from math import isfinite
from numbers import Real
import unicodedata

from app.document_classifier import fold

POLICY='spatial-field-consensus-v3'


def confidence(value):
    """Preserve zero; treat -1/absent/non-finite/out-of-range as unknown."""
    if isinstance(value,bool) or not isinstance(value,(Real,str)):
        return None
    try:
        number=float(value)
    except (TypeError,ValueError,OverflowError):
        return None
    return number if isfinite(number) and 0<=number<=100 else None


def spatially_attributed(candidate):
    box=candidate.get('bbox')
    if (not candidate.get('anchor_match') is True or candidate.get('boundary')!='inside_region'
            or not isinstance(box,(list,tuple)) or len(box)!=4):
        return False
    if any(isinstance(v,bool) or not isinstance(v,Real) or not isfinite(v) for v in box):
        return False
    if not (0<=box[0]<box[2] and 0<=box[1]<box[3]):
        return False
    roi=candidate.get('roi_bbox')
    if roi is None:
        return True
    return (isinstance(roi,(list,tuple)) and len(roi)==4
            and all(not isinstance(v,bool) and isinstance(v,Real) and isfinite(v) for v in roi)
            and roi[0]<=box[0] and roi[1]<=box[1] and roi[2]>=box[2] and roi[3]>=box[3])


def quality(candidate):
    mean=confidence(candidate.get('ocr_confidence'))
    minimum=confidence(candidate.get('minimum_token_confidence'))
    complete=candidate.get('confidence_complete',minimum is not None) is True
    if mean is None or mean==0 or minimum==0 or not complete:
        tier=0
    else:
        # Existing review boundary is used only to separate weak evidence.
        # Neither language nor OCR source contributes to this tier.
        tier=2 if mean>=65 else 1
    score=((mean or 0)+(minimum if minimum is not None else 0))/2
    return tier,score,mean,minimum


def written_marks(value):
    return sum(unicodedata.category(c)=='Mn' for c in unicodedata.normalize('NFD',value))


def choose_candidates(candidates, *, evidence=None):
    fields={};reviews={}
    for key in ('ho_ten','chuc_vu'):
        relevant=[c for c in candidates if c.get('field')==key]
        valid=[c for c in relevant if c.get('validation_status')=='VALID'
            and isinstance(c.get('value'),str) and c['value'].strip() and spatially_attributed(c)]
        if not valid:
            fields[key]=None;reviews[key]=True
            if evidence is not None:
                evidence[key]={'field_name':key,'selected_candidate_reason':'no_valid_spatial_candidate'}
            continue
        provenance=max(c.get('region_verified') is True for c in valid)
        pool=[c for c in valid if (c.get('region_verified') is True)==provenance]
        best_tier=max(quality(c)[0] for c in pool)
        pool=[c for c in pool if quality(c)[0]==best_tier]
        groups=defaultdict(list)
        for c in pool:groups[fold(c['value'])].append(c)
        def group_order(item):
            text,members=item
            passes={c.get('pass_id') or c.get('source') or 'unknown' for c in members}
            languages={c['ocr_language'] for c in members if c.get('ocr_language')}
            return (-len(passes),-len(languages),-max(quality(c)[1] for c in members),text)
        _,compatible=sorted(groups.items(),key=group_order)[0]
        # Only compare accent variants when their complete base phrase agrees.
        # Retain an OCR-observed spelling, never combine individual words.
        # This is a readable preview, ALWAYS REVIEW when spellings conflict.
        support=len({c.get('pass_id') or c.get('source') or 'unknown' for c in compatible})
        def variant_order(c):
            normalized=unicodedata.normalize('NFC',c['value']).casefold()
            marks=written_marks(normalized) if support>=2 and best_tier==2 else 0
            return (-marks,-quality(c)[1],normalized)
        chosen=sorted(compatible,key=variant_order)[0]
        fields[key]=chosen['value']
        _,_,mean,minimum=quality(chosen)
        values={unicodedata.normalize('NFC',c['value']).casefold() for c in valid}
        rejected=len(valid)!=len(relevant)
        reviews[key]=(not provenance or best_tier<2 or mean is None or mean<75
            or minimum is None or minimum<65 or len(values)>1 or rejected)
        if evidence is not None:
            evidence[key]={'field_name':key,'source':chosen['source'],
                'source_bbox':chosen['bbox'],'roi_bbox':chosen.get('roi_bbox'),
                'ocr_config':chosen.get('ocr_config'),'confidence':mean,
                'extraction_method':chosen.get('extraction_method'),
                'validation_reason':chosen.get('validation_reason','tokens_inside_region'),
                'selected_candidate_reason':'spatial_rank_needs_review' if reviews[key] else 'spatial_rank_supported'}
    return fields,reviews
