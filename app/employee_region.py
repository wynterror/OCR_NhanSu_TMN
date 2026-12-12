"""Colour/geometry proposals only; OCR anchors must verify a region separately.

Coordinates are in original image pixels. Scores are measured border coverage,
not probabilities. Pillow HSV avoids another native runtime dependency.
"""
from dataclasses import dataclass, asdict
from collections import deque
from PIL import Image, ImageChops, ImageFilter


@dataclass
class EmployeeRegion:
    bbox: tuple[int,int,int,int]
    detection_method: str
    detection_score: float | None
    is_verified: bool = False

    def to_dict(self):return asdict(self)


def detect_employee_info_regions(image, *, yellow_fill=False, pale_border=False):
    ratio=min(1,1200/max(image.size),(1_500_000/(image.width*image.height))**.5)
    small=image.resize((max(1,round(image.width*ratio)),max(1,round(image.height*ratio))))
    hsv=small.convert('HSV'); h,s,v=hsv.split()
    saturation_floor = 100 if pale_border else 140
    yellow=ImageChops.multiply(ImageChops.multiply(h.point(lambda x:255 if 24<=x<=53 else 0),s.point(lambda x:255 if x>=saturation_floor else 0)),v.point(lambda x:255 if x>=150 else 0))
    if yellow_fill:
        # Keep white strokes near yellow pixels. Large bright areas and
        # decoration still need to pass the four-edge and interior checks.
        white=ImageChops.multiply(s.point(lambda x:255 if x<40 else 0),v.point(lambda x:255 if x>235 else 0))
        with yellow.filter(ImageFilter.MaxFilter(9)) as near_yellow:
            mask=ImageChops.multiply(white,near_yellow)
        white.close()
    else:
        mask=yellow
    # Pale strokes can break at the rounded corners after downsampling.
    # Reconnect them for contour finding while checking all four edges on
    # the original mask below, separately from OCR label verification.
    closed=mask.filter(ImageFilter.MaxFilter(5 if yellow_fill or pale_border else 3)).filter(ImageFilter.MinFilter(3))
    width,height=closed.size; pixels=bytearray(closed.tobytes()); found=[]
    for index in range(len(pixels)):
        if not pixels[index]:continue
        queue=deque([index]);pixels[index]=0;left=right=index%width;top=bottom=index//width;count=0
        while queue:
            p=queue.popleft();x,y=p%width,p//width;count+=1
            left=min(left,x);right=max(right,x);top=min(top,y);bottom=max(bottom,y)
            for n in (p-1 if x else -1,p+1 if x+1<width else -1,p-width if y else -1,p+width if y+1<height else -1):
                if n>=0 and pixels[n]:pixels[n]=0;queue.append(n)
        w,hh=right-left+1,bottom-top+1
        if w<width*.15 or hh<height*.055 or not 1.5<w/hh<12 or count/(w*hh)>.4:continue
        # Rounded corners are tolerated; all four straight edges must exist.
        a,b=left+round(w*.12),right-round(w*.12);c,d=top+round(hh*.2),bottom-round(hh*.2)
        raw=mask.load()
        horizontal=lambda yy:sum(any(raw[x,y] for y in range(max(0,yy-3),min(height,yy+4))) for x in range(a,b+1))/max(1,b-a+1)
        vertical=lambda xx:sum(any(raw[x,y] for x in range(max(0,xx-3),min(width,xx+4))) for y in range(c,d+1))/max(1,d-c+1)
        score=min(horizontal(top),horizontal(bottom),vertical(left),vertical(right))
        if score<.55:continue
        # Move INSIDE the detected stroke. Never expand toward outside text.
        inset=max(2,round(3/ratio))
        box=(max(0,round(left/ratio)+inset),max(0,round(top/ratio)+inset),min(image.width,round((right+1)/ratio)-inset),min(image.height,round((bottom+1)/ratio)-inset))
        if yellow_fill:
            yellow_pixels=yellow.load()
            samples=[yellow_pixels[x,y]>0 for x in range(a,b+1,3) for y in range(c,d+1,3)]
            # Dense blue lettering can occupy more than half of this inset.
            if not samples or sum(samples)/len(samples)<.4:continue
        method='yellow_fill_white_border' if yellow_fill else 'yellow_border'
        if box[2]>box[0] and box[3]>box[1]:found.append(EmployeeRegion(box,method,round(score,4)))
    for obj in (small,hsv,h,s,v,mask,closed):obj.close()
    if yellow_fill:yellow.close()
    return sorted(found,key=lambda r:r.detection_score,reverse=True)[:3]


def contained(word,box,minimum=1.0):
    x,y,w,h=(word.get(k,0) for k in ('left','top','width','height'))
    if w<=0 or h<=0:return False
    l,t,r,b=box;intersection=max(0,min(x+w,r)-max(x,l))*max(0,min(y+h,b)-max(y,t))
    return l<=x+w/2<=r and t<=y+h/2<=b and intersection/(w*h)>=minimum-1e-9


def spatial_lines(words):
    groups=[]
    for word in sorted(words,key=lambda w:(w.get('top',0)+w.get('height',0)/2,w.get('left',0))):
        center=word['top']+word['height']/2
        matches=[g for g in groups if abs(g['center']-center)<=max(g['height'],word['height'])*.45]
        if matches:
            g=min(matches,key=lambda g:abs(g['center']-center));g['words'].append(word)
            g['height']=max(g['height'],word['height'])
        else:groups.append({'center':center,'height':word['height'],'words':[word]})
    lines=[]
    for group in groups:
        tokens=sorted(group['words'],key=lambda w:w['left']);cluster=[]
        for word in tokens:
            if cluster:
                previous=cluster[-1]
                gap=word['left']-previous['left']-previous['width']
                if gap>max(word['height'],previous['height'])*3:
                    lines.append(cluster);cluster=[]
            cluster.append(word)
        if cluster:lines.append(cluster)
    return lines


def anchor_region(words,image_size):
    from app.document_classifier import fold
    lines=spatial_lines(words);names=[];roles=[]
    for line in lines:
        text=fold(' '.join(w['text'] for w in line))
        if text.startswith(('anh ','chi ','ho ten ')):names.append(line)
        if text.startswith('chuc vu '):roles.append(line)
    pairs=[]
    for a in names:
        for b in roles:
            height=max(w['height'] for w in a+b);gap=b[0]['top']-a[0]['top']
            if 0<gap<height*5 and abs(a[0]['left']-b[0]['left'])<height*4:
                selected=a+b;l=min(w['left'] for w in selected);t=min(w['top'] for w in selected)
                r=max(w['left']+w['width'] for w in selected);bot=max(w['top']+w['height'] for w in selected)
                if (r-l)*(bot-t)<image_size[0]*image_size[1]*.3:pairs.append(EmployeeRegion((l,t,r,bot),'anchor_cluster',None))
    # Unverified boundary remains REVIEW; ambiguity is never a full-image crop.
    return pairs[0] if len(pairs)==1 else None
