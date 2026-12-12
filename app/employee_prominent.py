"""Locate and read the unboxed name/title pair on a welcome poster."""
import math
import re
from statistics import median

from app.document_classifier import WELCOME_ANCHOR, anchor_score, fold
from app.employee_candidates import choose_candidates, confidence
from app.employee_region import EmployeeRegion, contained, spatial_lines
from app.new_employee_extractor import _display_name, _display_position

BIO = re.compile(r'^(?:sinh ngay|ngay sinh|cong tac tai|kinh nghiem|thong tin lien he|dien thoai|sdt)\b')
NON_IDENTITY = re.compile(r'\b(?:chao mung|chao don|kinh nghiem|cong tac tai|ngay gia nhap|ngay sinh|sinh ngay|thong tin lien he|da co|trong linh vuc|gia dinh)\b')
HONORIFIC = re.compile(r'^(?:anh|chi)\s+')
# Preserve the accent here. Folding a potential role would confuse “Chỉ” with “Chị”.
PERSONAL_HONORIFIC = re.compile(r'^(?:anh|chị)\s+', re.I)
ROLE_LABEL = re.compile(r'^chuc vu\b')


def line_text(line):
    return ' '.join(word['text'] for word in line)


def bounds(line):
    return (
        min(word['left'] for word in line), min(word['top'] for word in line),
        max(word['left'] + word['width'] for word in line),
        max(word['top'] + word['height'] for word in line),
    )


def center(line):
    return median(word['top'] + word['height'] / 2 for word in line)


def plausible_text(text):
    return bool(text and len(text) <= 120 and not NON_IDENTITY.search(fold(text))
                and not any(char.isdecimal() for char in text))


def locate_pair(words, size):
    # Full-image OCR localizes the rows. Its readings of the stylized title
    # and name are deliberately not used as business values.
    lines = sorted(spatial_lines(words), key=center)
    pairs = []
    for index, heading in enumerate(lines):
        if anchor_score(line_text(heading), WELCOME_ANCHOR) < .9:
            continue
        following = lines[index + 1:]
        # Stop before biography, even if a lower row resembles an honorific.
        boundary = next((i for i, line in enumerate(following) if BIO.match(fold(line_text(line)))), None)
        if boundary is None:
            continue
        for name, raw_role in zip(following[:boundary], following[1:boundary]):
            name_text, role_text = map(line_text, (name, raw_role))
            if (not HONORIFIC.match(fold(name_text)) or len(fold(name_text).split()) < 3
                    or not plausible_text(name_text) or not plausible_text(role_text)
                    or ROLE_LABEL.match(fold(role_text))):
                continue
            role_height = median(word['height'] for word in raw_role)
            # Reject tall decorative fragments and stop at the first large
            # horizontal break. Keep a single coherent line.
            role = []
            for word in raw_role:
                if not .45 * role_height <= word['height'] <= 1.65 * role_height:
                    if role:
                        break
                    continue
                if role and word['left'] - (role[-1]['left'] + role[-1]['width']) > role_height * 1.5:
                    break
                role.append(word)
            if len(role) < 2:
                continue
            nl, nt, nr, nb = bounds(name)
            rl, rt, rr, rb = bounds(role)
            gap = center(role) - center(name)
            if (not .7 * role_height <= gap <= 3 * role_height
                    or min(nr, rr) - max(nl, rl) < .75 * (rr - rl)
                    or rr - rl > nr - nl + role_height
                    or bounds(heading)[3] >= nt):
                continue
            split = (nb + rt) / 2
            bio_top = bounds(following[boundary])[1]
            if not center(name) < split < center(role) or rb >= bio_top:
                continue
            name_pad, role_pad = .18 * (nb - nt), .3 * role_height
            boxes = {
                'ho_ten': (max(0, math.floor(nl - name_pad)), max(0, math.floor(nt - name_pad)),
                           min(size[0], math.ceil(nr + name_pad)), math.floor(split)),
                'chuc_vu': (max(0, math.floor(rl - role_pad)), math.floor(split),
                            min(size[0], math.ceil(rr + role_pad)), min(size[1], int(bio_top), math.ceil(rb + role_pad))),
            }
            union_width = max(box[2] for box in boxes.values()) - min(box[0] for box in boxes.values())
            union_height = boxes['chuc_vu'][3] - boxes['ho_ten'][1]
            if union_width * union_height < size[0] * size[1] * .3:
                pairs.append(boxes)
    return pairs[0] if len(pairs) == 1 else None


def locate_role_anchored_pair(words, size):
    """Bound an unrecognized name from the prominent role and biography."""
    lines = sorted(spatial_lines(words), key=center)
    pairs = []
    for index, heading in enumerate(lines):
        heading_text = line_text(heading)
        if (bounds(heading)[1] >= size[1] * .32
                or not fold(heading_text).startswith('chao mung nhan ')
                or anchor_score(heading_text, WELCOME_ANCHOR) < .85):
            continue
        following = lines[index + 1:]
        biography = next((i for i, line in enumerate(following) if BIO.match(fold(line_text(line)))), None)
        if not biography or sum(bool(BIO.match(fold(line_text(line)))) for line in following[biography:biography+4]) < 2:
            continue
        # A detected name has its own tighter path. A tentative role must be
        # the last coherent line before biography, never a line below it.
        role = following[biography - 1]
        if len(role) < 3:
            continue
        height = median(word['height'] for word in role)
        right_boundary = size[0]
        while len(role)>=4:
            last, penultimate = role[-1], role[-2]
            gap = last['left'] - penultimate['left'] - penultimate['width']
            gaps = [max(0, second['left'] - first['left'] - first['width']) for first, second in zip(role[:-2], role[1:-1])]
            narrow_detached=(len(last['text'])==1 and last['width']<=.4*height
                             and gap>max(height*.4,median(gaps)*1.35))
            decoration=not last['text'].isalpha() and last['text'] not in '-–/&().'
            if not (narrow_detached and (decoration or (confidence(last.get('confidence')) or 0)<65)):
                break
            # Do not let crop padding put an excluded background glyph back.
            right_boundary=last['left']-gap*.35
            role=role[:-1]
        role_text = line_text(role)
        if not plausible_text(role_text) or PERSONAL_HONORIFIC.match(role_text) or ROLE_LABEL.match(fold(role_text)):
            continue

        left, top, right, bottom = bounds(role)
        names=[line for line in following[:biography-1] if PERSONAL_HONORIFIC.match(line_text(line))]
        if names:
            # Linux may find a rough name row which Windows misses. Retain
            # the tighter pair path and require compatible geometry here too.
            nl, _, nr, _=bounds(names[0])
            if (len(names)!=1 or min(nr,right)-max(nl,left)<.75*(right-left)
                    or not .7*height<=center(role)-center(names[0])<=3*height):
                continue
        bio_left, bio_top, bio_right, _ = bounds(following[biography])
        overlap = min(right, bio_right) - max(left, bio_left)
        if (not .4 * height <= bio_top - bottom <= 2.8 * height
                or overlap < .5 * (right - left)
                or height < 1.15 * median(token['height'] for token in following[biography])):
            continue
        name_top = math.floor(top - 2.55 * height)
        name_bottom = math.floor(top - .24 * height)
        if name_top <= bounds(heading)[3] or name_bottom <= name_top:
            continue
        name_left = max(0, math.floor(left - 4.2 * height))
        name_right = min(size[0], math.ceil(right + 4.2 * height))
        if (name_right - name_left) * (bio_top - name_top) >= size[0] * size[1] * .3:
            continue
        padding = .3 * height
        pairs.append({'ho_ten': (name_left, name_top, name_right, name_bottom),
                      'chuc_vu': (max(0, math.floor(left - padding)), name_bottom,
                                  math.ceil(min(right + padding, right_boundary)),
                                  min(int(bio_top), math.ceil(bottom + padding)))})
    return pairs[0] if len(pairs) == 1 else None


def line_candidate(words, box, field, mode, language, profile, method):
    if not words or not all(contained(word, box) for word in words):
        return None
    ordered = sorted(words, key=lambda word: word['left'])
    value = line_text(ordered).strip(' .,:;')
    if not plausible_text(value):
        return None
    if field == 'ho_ten':
        match = HONORIFIC.match(fold(value))
        if not match:
            return None
        value = re.sub(r'^\S+\s+', '', value, count=1)
        if value.isascii() or not 2 <= len(value.split()) <= 7 or not all(part.isalpha() for part in value.split()):
            return None
        value = _display_name(value)
    else:
        valid = all(char.isalpha() or char in ' -–/&().' for char in value)
        if not valid or not 2 <= len(value.split()) <= 12 or ROLE_LABEL.match(fold(value)):
            return None
        value = _display_position(value)
    scores = [confidence(word.get('confidence')) for word in ordered]
    known = [score for score in scores if score is not None]
    return {
        'field': field, 'value': value, 'source': 'prominent_line:' + mode,
        'ocr_language': language, 'bbox': bounds(ordered), 'line_count': 1,
        'roi_bbox': box, 'source_bbox': bounds(ordered), 'extraction_method': method,
        'ocr_config': {'preprocessing': mode, 'language': language, 'profile': profile, 'psm': 7},
        'validation_reason': 'text_inside_field_crop',
        'anchor_match': True, 'region_verified': True, 'boundary': 'inside_region',
        'validation_status': 'VALID', 'confidence_complete': len(known) == len(ordered),
        'ocr_confidence': sum(known) / len(known) if known else None,
        'minimum_token_confidence': min(known) if known else None,
    }


def read_prominent_pair(image, words, run):
    boxes = locate_pair(words, image.size)
    method = 'prominent_lines'
    if boxes is None:
        boxes = locate_role_anchored_pair(words, image.size)
        method = 'prominent_role_anchor'
    if boxes is None:
        return None, [], {}, {}
    candidates = []
    for field in ('chuc_vu', 'ho_ten'):
        box = boxes[field]
        if field == 'ho_ten':
            recipes = (('white', 'vie+eng', 'employee'), ('gray', 'vie+eng', 'employee'))
        elif method == 'prominent_role_anchor':
            recipes = (('gray', 'vie', 'employee'), ('white', 'vie', 'fast'))
        else:
            recipes = (('red_core', 'vie', 'fast'), ('red_core_2x', 'vie', 'fast'))
        for mode, language, profile in recipes:
            candidate = line_candidate(run(box, mode, language, 7, profile), box, field,
                                       mode, language, profile, method)
            if candidate is not None:
                candidates.append(candidate)
    _, review = choose_candidates(candidates)
    # Two renderings of the same field must both meet the confidence floor.
    # A low-confidence duplicate cannot corroborate the stronger reading.
    accepted = {}
    for field in boxes:
        readings = [c for c in candidates if c['field'] == field]
        accepted[field] = len(readings) == 2 and not review[field] and all(
            c['confidence_complete'] and c['ocr_confidence'] >= 75
            and c['minimum_token_confidence'] >= 65 for c in readings
        )
    region = EmployeeRegion(
        (min(box[0] for box in boxes.values()), min(box[1] for box in boxes.values()),
         max(box[2] for box in boxes.values()), max(box[3] for box in boxes.values())),
        method, None, any(accepted.values()),
    )
    for candidate in candidates:
        candidate['region_verified'] = region.is_verified
    return region, candidates, accepted, boxes
