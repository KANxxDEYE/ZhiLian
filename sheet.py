"""Local layout detection for vertically stacked, numbered questions."""
from dataclasses import dataclass
import re
import asyncio
import cv2
import numpy as np
from capture import recognize
import unicodedata
from question import Question, LABEL

NUMBER=re.compile(r"^(?:第\s*)?(\d{1,4})\s*(?:[.·,、)．:。•﹑]|题)\s*(?!\d[.])")
SECTION=re.compile(r"^(多选题|多项选择题|单选题|单项选择题|判断题|不定项选择题)")
BOOL=re.compile(r"^[√✓✔✗×✘Xx孑7Vv丿乂义对错0○☐\s]{0,3}(正确|错误|TRUE|FALSE)$",re.I)
TAG=re.compile(r"^第?\d{1,3}[章童节]$")
KINDS={"多项选择题":"多选题","单项选择题":"单选题"}


@dataclass
class Item:
    number:int
    kind:str
    q:Question

    def describe(self,answer):
        return {"A":"正确","B":"错误"}.get(answer,answer) if self.kind=="判断题" else answer

    def check(self,answer):
        if not answer or not set(answer)<=self.q.points.keys() or len(set(answer))!=len(answer):
            raise ValueError(f"第 {self.number} 题答案与选项不符。")
        if self.kind in ("判断题","单选题") and len(answer)!=1:
            raise ValueError(f"第 {self.number} 题只能选一个答案。")
        if self.kind=="多选题" and len(answer)<2:
            raise ValueError(f"第 {self.number} 题标注为多选，但模型只返回一个选项。")


def normalized(rows):
    lines=[]
    for raw,*pos in rows:
        text=unicodedata.normalize("NFKC",raw).strip()
        text=re.sub(r"^[(【](\d{1,4})[)】]",r"\1.",text)
        text=re.sub(r"^(\d{1,3})(?=[\u4e00-\u9fff]{3,})",r"\1.",text)
        text=re.sub(r"^([A-Ha-h])(?=[\u4e00-\u9fff])",r"\1.",text)
        lines.append((text,*pos))
    lines.sort(key=lambda r:(r[2],r[1]))
    # OCR sometimes splits the number and stem into neighbouring boxes.
    for i,(text,x,y,l,t,r,b) in enumerate(lines):
        if re.fullmatch(r"\d{1,3}",text) and any(
                abs(y-o[2])<=max(4,(b-t)//2) and 0<=o[3]-r<max(32,2*(b-t))
                and len(o[0])>=3 and not TAG.fullmatch(o[0]) for o in lines):
            lines[i]=(text+".",x,y,l,t,r,b)
    return lines


def headings(lines,default="选择题"):
    heads=[]
    kind=default
    for row in lines:
        title=SECTION.match(row[0])
        if title:
            kind=KINDS.get(title[1],title[1])
        match=NUMBER.match(row[0])
        if match and not TAG.fullmatch(row[0]):
            heads.append((int(match[1]),row,kind,match.end()))
    if heads:
        return heads
    # On pages with no readable numbers, anchor each group to its own stem.
    # Only use a standalone text row above the first option, never another option.
    kind=default
    for i,row in enumerate(lines):
        title=SECTION.match(row[0])
        if title:
            kind=KINDS.get(title[1],title[1])
            continue
        label=LABEL.match(row[0])
        if not ((label and label[1].upper()=="A") or BOOL.fullmatch(row[0])):
            continue
        above=[r for r in lines[:i] if r[6]<row[4] and not TAG.fullmatch(r[0])]
        if not above:continue
        stem=above[-1]
        if any(BOOL.fullmatch(o[0]) or LABEL.match(o[0]) for o in above if abs(o[2]-stem[2])<6):continue
        if len(stem[0])<4 or SECTION.match(stem[0]) or row[4]-stem[6]>max(120,8*(row[6]-row[4])):continue
        if heads and heads[-1][1]==stem:continue
        heads.append((len(heads)+1,stem,kind,0))
    return heads


def is_sheet(rows):
    lines=normalized(rows)
    heads=headings(lines)
    groups=sum(bool(re.match(r"^A(?:[.、:]|$)",r[0],re.I)) for r in lines)
    pairs=sum(bool(BOOL.fullmatch(r[0])) for r in lines)
    section=any(SECTION.match(r[0]) for r in lines)
    if heads and groups and any(r[2]<heads[0][1][4] and LABEL.match(r[0]) for r in lines):
        return True
    return (bool(heads) and (len(heads)>=2 or section or pairs>0 or groups>1)) or (
        section and (groups>=1 or pairs>=2)) or groups>=2 or pairs>=4


def split(rows,size,default="选择题",*,bottom=False,issues=None):
    lines=normalized(rows)
    heads=headings(lines,default)
    items=[]
    for i,(number,head,kind,start) in enumerate(heads):
        if items and number!=items[-1].number+1:break
        def skip(reason):
            if issues is not None:issues.append(f"第 {number} 题{reason}")
        end=heads[i+1][1][4] if i+1<len(heads) else size[1]
        block=[r for r in lines if head[4]<=r[2]<end and r!=head and not TAG.fullmatch(r[0])
               and not SECTION.match(r[0]) and r[0] not in ("下一题","上一题","提交","交卷")]
        ambiguous=False
        flags={}
        letters={}
        for r in block:
            s,x,y,l,t,right,b=r
            if kind=="判断题":
                word=truth_word(s)
                if word:s=word
                elif LABEL.fullmatch(s):continue
            boolean=BOOL.fullmatch(s)
            letter=LABEL.match(s)
            if boolean:
                k="A" if boolean[1].upper() in ("正确","TRUE") else "B"
                if k in flags:ambiguous=True
                flags[k]=r
            elif letter:
                k=letter[1].upper()
                if k in letters:ambiguous=True
                letters[k]=(r,s[letter.end():])
        if ambiguous:
            skip("存在重复按钮，题号可能漏识别")
            continue
        if flags:
            if len(flags)!=2 or letters:
                skip("未同时读到正确和错误按钮")
                continue
            kind="判断题"
            points={k:((r[3]+r[5])//2,r[2]) for k,r in flags.items()}
            options={"A":"正确","B":"错误"}
            used=list(flags.values())
        else:
            if len(letters)<2 or sorted(letters)!=list("ABCDEFGH"[:len(letters)]):
                skip("缺少连续选项，已识别 "+("、".join(sorted(letters)) or "0 项"))
                continue
            if i==len(heads)-1 and len(letters)<4 and not bottom:
                skip("尚未显示完整")
                continue
            if kind=="判断题":
                skip("判断按钮不明确")
                continue
            points={k:r[1:3] for k,(r,s) in letters.items()}
            options={k:s for k,(r,s) in letters.items()}
            used=[r for r,s in letters.values()]
            first=min(r[4] for r in used)
            for r in block:
                if r in used or r[2]<first or r[0] in ("O","○","□","厂"):continue
                candidates=[(a[2],a[1],k) for k,(a,_) in letters.items()
                            if a[2]<=r[2]+max(5,(r[6]-r[4])*.55) and a[1]<r[1]]
                if not candidates:continue
                y,x,k=max(candidates)
                if r[2]-y>max(36,2.3*(r[6]-r[4])):continue
                options[k]+=r[0]
                used.append(r)
            if not all(options.values()):
                skip("选项文字缺失")
                continue
        top=min(r[4] for r in used)
        stem_rows=[r for r in block if r[2]<top and r[1]>head[1]-10]
        stem=head[0][start:]+"".join(r[0] for r in stem_rows)
        used.extend(stem_rows)
        if not stem or max(r[6] for r in used)>size[1]-5:
            skip("题干或选项被截断")
            continue
        used.append(head)
        bounds=(max(0,min(r[3] for r in used)-18),max(0,head[4]-10),
                min(size[0],max(r[5] for r in used)+20),min(end,max(r[6] for r in used)+12))
        prefix="屏内" if start==0 else ""
        text=f"{prefix}第 {number} 题 · {kind}  {stem}\n"+"\n".join(f"{k}. {options[k]}" for k in sorted(options))
        items.append(Item(number,kind,Question(text,points,bounds)))
    return items


def recover(image,rows,*,bottom=False,default="选择题"):
    """Try alternative OCR scales, retaining one consistent coordinate system."""
    issues=[]
    best=split(rows,image.size,default,bottom=bottom,issues=issues)
    n=len(headings(normalized(rows)))
    if best and len(best)==n and not issues:
        return best,issues
    for factor in (1.25,.85,1.55):
        if image.width*image.height*factor*factor>23000000:continue
        scaled=image.resize((round(image.width*factor),round(image.height*factor)))
        found=asyncio.run(recognize(scaled,"bounds"))
        mapped=[(s,*(round(v*image.size[i%2]/scaled.size[i%2]) for i,v in enumerate(coords))) for s,*coords in found]
        problems=[]
        candidate=split(mapped,image.size,default,bottom=bottom,issues=problems)
        if candidate and (not best or len(candidate)>len(best) or (
                len(candidate)==len(best) and len(problems)<len(issues))):
            best,issues=candidate,problems
        if best and len(best)>=n and not issues:break
    return best,issues


def relocate(original,full,items):
    """Verify the visible questions against the actual pixels in the mosaic."""
    if not items:
        return []
    if original.width!=full.width:
        raise ValueError("窗口宽度改变，未点击。")
    result=[]
    for item in items:
        q=item.q
        l,t,r,b=q.bounds
        region=original.crop(q.bounds).convert("L")
        if region.tobytes()==full.crop(q.bounds).convert("L").tobytes():
            dy=0
        else:
            # Look near the expected position. Never use the printed number alone.
            margin=min(240,original.height//3)
            start=max(0,t-margin)
            ref=np.asarray(region)
            search=np.asarray(full.crop((l,start,r,min(full.height,b+margin))).convert("L"))
            if ref.std()<3 or len(search)<len(ref):
                raise ValueError("无法核实原题画面，未点击。")
            scores=cv2.matchTemplate(search,ref,cv2.TM_CCOEFF_NORMED).ravel()
            best=int(scores.argmax())
            if scores[best]<.93 or np.any((scores>.91)&(np.abs(np.arange(len(scores))-best)>5)):
                raise ValueError(f"原第 {item.number} 题画面已改变或出现多个匹配，未点击。")
            dy=start+best-t
        pts={k:(x,y+dy) for k,(x,y) in q.points.items()}
        if result and min(y for x,y in pts.values())<=max(y for x,y in result[-1].q.points.values()):
            raise ValueError("题目位置重叠，未点击。")
        result.append(Item(item.number,item.kind,Question(q.text,pts,(l,t+dy,r,b+dy))))
    return result


def extend(original,full,items,*,bottom=False,retry=False):
    """OCR only new content. Keep coordinates relative to the entire stitched image."""
    prefix=relocate(original,full,items)
    cut=prefix[-1].q.bounds[3] if prefix else 0
    if full.height-cut<45:
        return prefix,[]
    tail=full.crop((0,cut,full.width,full.height))
    rows=asyncio.run(recognize(tail,"bounds"))
    kind=prefix[-1].kind if prefix else "选择题"
    issues=[]
    more=split(rows,tail.size,kind,bottom=bottom,issues=issues)
    expected=None
    if prefix and not prefix[-1].q.text.startswith("屏内"):
        expected=prefix[-1].number+1
    if retry and expected and more and not more[0].q.text.startswith("屏内") and more[0].number!=expected:
        # A single misread digit must not make us skip the actual next question.
        for factor in (1.25,.85):
            if tail.width*tail.height*factor*factor>23000000:continue
            scaled=tail.resize((round(tail.width*factor),round(tail.height*factor)))
            raw=asyncio.run(recognize(scaled,"bounds"))
            mapped=[(s,*(round(v*tail.size[i%2]/scaled.size[i%2]) for i,v in enumerate(coords))) for s,*coords in raw]
            candidate=split(mapped,tail.size,kind,bottom=bottom)
            if candidate and candidate[0].number==expected and not candidate[0].q.text.startswith("屏内"):
                more,rows,issues=candidate,mapped,[]
                break
    elif retry:
        more,issues=recover(tail,rows,bottom=bottom,default=kind)
    if not more:
        return prefix,issues
    if prefix:
        prev=prefix[-1]
        temporary=prev.q.text.startswith("屏内")
        if not temporary and not more[0].q.text.startswith("屏内") and more[0].number!=prev.number+1:
            return prefix,[f"第 {prev.number} 题后读到第 {more[0].number} 题，未跨过缺失题目。"]
        # Do not jump over a question with a missing number or clipped heading.
        top=more[0].q.bounds[1]
        if any(r[2]<top and (LABEL.match(r[0]) or BOOL.fullmatch(r[0])) for r in normalized(rows)):
            return prefix,["衔接区域存在未归属的选项，已保留前面的完整题目。"]
    result=list(prefix)
    for item in more:
        q=item.q
        l,t,r,b=q.bounds
        number=item.number
        text=q.text
        if prefix and text.startswith("屏内"):
            number=len(result)+1
            text=re.sub(r"^屏内第 \d+ 题",f"屏内第 {number} 题",text)
        pts={k:(x,y+cut) for k,(x,y) in q.points.items()}
        result.append(Item(number,item.kind,Question(text,pts,(l,t+cut,r,b+cut))))
    return result,issues

def progress_card(image,rows):
    """Match a single progress header, aligned outlined badges and a confirmation footer."""
    import cv2
    import numpy as np
    from question import parse
    heads=[r for r in rows if re.search(r"(?:单选|多选|选择|题|第).*?\d+\s*[/／]\s*\d+",r[0])]
    foot=[r for r in rows if r[0].strip()=="确认答案"]
    if len(heads)!=1 or len(foot)!=1:return None
    start,end=heads[0][6],foot[0][4]
    if end<=start:return None
    gray=np.asarray(image.convert("L"))[start:end]
    groups=[]
    for threshold in (232,241,220):
        circles=[]
        for contour in cv2.findContours((gray<threshold).astype("uint8"),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0]:
            x,y,w,h=cv2.boundingRect(contour)
            if not (14<=w<=72 and .9*w<=h<=1.1*w and .63<cv2.contourArea(contour)/(w*h)<.83):continue
            if cv2.arcLength(contour,True)>3.6*w:continue
            cx,cy=x+w//2,y+h//2
            if not (gray[cy-h//4:cy+h//4,cx-w//4:cx+w//4]<186).any():continue
            if any(abs(cx-a)<4 and abs(cy-b)<4 for a,b,_ in circles):continue
            circles.append((cx,cy,w))
        for cx,cy,d in circles:
            group=sorted([p for p in circles if abs(p[0]-cx)<=d*.2 and abs(p[2]-d)<=d*.22],key=lambda p:p[1])
            if not 3<=len(group)<=8:continue
            gaps=np.diff([p[1] for p in group])
            if min(gaps)<1.35*d or max(gaps)>1.18*min(gaps):continue
            groups.append(group)
    if not groups:return None
    group=max(groups,key=len)
    if any(abs(g[0][0]-group[0][0])>5 for g in groups):
        raise ValueError("检测到多列选项，无法唯一定位。")
    cx,cy,d=group[0]
    stem=[r for r in rows if start<=r[2]<start+cy-d*.6 and r[5]>=cx-d]
    if not stem:return None
    result=[heads[0]]+[(r[0].replace("不包舍","不包含"),*r[1:]) for r in stem]
    alternate=None
    for key,(x,y,w) in zip("ABCDEFGH",group):
        y+=start
        line=sorted([r for r in rows if abs(r[2]-y)<w*.55 and r[5]>=x-w//2],key=lambda r:r[3])
        words=[]
        for r in line:
            label=unicodedata.normalize("NFKC",r[0]).strip()
            if r[3]<x+w*.55:
                match=re.match(r"^[（(○]?([A-H])[)）.、》\s]*",label)
                if match and match[1]!=key:raise ValueError("选项字母与排列顺序不一致，已停止。")
                if not match:continue
                label=label[match.end():]
            if label:words.append(label)
        if not words:
            if alternate is None:
                factor=24/d
                scaled=image.resize((round(image.width*factor),round(image.height*factor)))
                alternate=asyncio.run(recognize(scaled,"bounds"))
            for item in alternate:
                if abs(item[2]/factor-y)<w*.55 and item[3]/factor>x+w*.55:
                    words.append(item[0])
                    line.append((item[0],*(round(v/factor) for v in item[1:])))
        if not words:raise ValueError(f"已定位 {len(group)} 个圆形选项，{key} 项文字未读全。")
        result.append((key+". "+"".join(words),x,y,x-w//2,y-w//2,max(r[5] for r in line),y+w//2))
    return parse(result,image.size)


def pager_card(image,rows):
    """Recover a wide colored Next control and equally spaced option cards."""
    from PIL import Image
    from question import parse,NEXT
    if not any(r[0].strip() in ("标记","上一题","標記") for r in rows):return None
    rgb=np.asarray(image.convert("RGB"))
    width,height=image.size
    saturated=(rgb.max(2)-rgb.min(2)>70)&(rgb.max(2)>145)
    contours=cv2.findContours(saturated.astype("uint8"),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
    buttons=[(x,y,w,h) for c in contours for x,y,w,h in [cv2.boundingRect(c)]
             if w>width*.32 and 24<=h<=110 and y>height*.45 and saturated[y:y+h,x:x+w].mean()>.75]
    if len(buttons)!=1:return None
    x,y,w,h=buttons[0]
    if not any(r[1]<x and abs(r[2]-y-h/2)<h/2 and r[0] in ("标记","上一题","標記") for r in rows):return None
    # Small white-on-color captions are often omitted by full-screen Windows OCR.
    cx,cy=x+w//2,y+h//2
    tile=image.crop((cx-round(h*1.2),cy-round(h*.4),cx+round(h*1.2)-1,cy+round(h*.4))).convert("L")
    tile=tile.resize((117,40)).point(lambda v:0 if v>200 else 255)
    sample=Image.new("L",(500,200),255)
    for i in range(3):
        for j in range(4):sample.paste(tile,(10+117*i,10+44*j))
    labels=asyncio.run(recognize(sample,True))
    def confirmed(words):
        return sum(r[0].strip() in ("下一题","下一題") for r in words)>=2
    if not confirmed(labels):
        from PIL import ImageOps
        sample=Image.new("L",(650,900),255)
        raw=image.crop((cx-round(1.18*h),cy-round(.41*h),cx+round(1.18*h),cy+round(.41*h))).convert("L")
        for j in range(16):
            tile=raw.point(lambda v:0 if v>175+j*5 else 255)
            box=ImageOps.invert(tile).getbbox()
            if not box or not 2.2<(box[2]-box[0])/(box[3]-box[1])<3.8:continue
            for i in range(5):
                sample.paste(tile.crop(box).resize((45+i*7,16+i*2)),(10+120*i,10+53*j))
        labels=asyncio.run(recognize(sample,True))
        if not confirmed(labels):return None
    if any(re.search("提交|交卷|确认|结束|上[一题]",r[0]) for r in labels):return None
    if np.any(rgb[y+h//4:y+3*h//4,x+8:cx-round(h*1.2)].min(2)>210) or np.any(rgb[y+h//4:y+3*h//4,cx+round(h*1.2):x+w-8].min(2)>210):return None
    gray=np.asarray(image.convert("L"))
    bars=cv2.morphologyEx((gray[:y]<245).astype("uint8"),cv2.MORPH_OPEN,np.ones((1,max(10,w//2)),np.uint8))
    boxes=sorted([cv2.boundingRect(c) for c in cv2.findContours(bars,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
                  if cv2.boundingRect(c)[2]>=w*.75],key=lambda b:b[1])
    cards=[]
    for l,t,ww,hh in boxes:
        if .8*h<hh<1.22*h:cards.append((l,t+hh//2,ww))
    # Pair the top and bottom border of each unfilled card.
    lines=[b for b in boxes if b[3]<.1*h and b[1]<y-.15*h and b[2]<.99*width]
    if len(lines)%2:return None
    for a,b in zip(lines[::2],lines[1::2]):
        if not .8*h<b[1]-a[1]<1.22*h:return None
        cards.append((a[0],(a[1]+b[1])//2,a[2]))
    cards.sort(key=lambda c:c[1])
    if not 3<=len(cards)<=8 or max(c[2] for c in cards)-min(c[2] for c in cards)>h:return None
    if any(not h<=b[1]-a[1]<=1.6*h for a,b in zip(cards,cards[1:])):return None
    stem=[r for r in rows if cards[0][1]-1.8*h<r[2]<cards[0][1]-.55*h]
    if not stem:return None
    # A second contrast pass can recover small numeric superscripts.
    if any("×" in r[0] for r in rows):
        contrast=image.convert("L")
        inner=(x+3,y+1,x+w-2,y+h-2)
        contrast.paste(contrast.crop(inner).point(lambda v:0 if v>200 else 255),inner[:2])
        extra=asyncio.run(recognize(contrast,"bounds"))
        if sum("×10" in r[0] for r in extra)>sum("×10" in r[0] for r in rows):rows=extra
    selected=[]
    entries=list(stem)
    for key,(l,t,ww) in zip("ABCDEFGH",cards):
        parts=sorted([r for r in rows if abs(r[2]-t)<.45*h and l<=r[1]<l+ww],key=lambda r:r[1])
        words=[]
        for r in parts:
            text=r[0]
            if r[1]-l<.77*h:
                if text[:1] in "ABCDEFGH" and text[0]!=key:return None
                text=re.sub(r"^[A-H0○（(][.、 ]?","",text)
            if text:words.append(re.sub(r"×10(\d+)(?=[a-zA-Z])",r"×10^\1",text))
        if not words:return None
        if saturated[t-h//4:t+h//4,l:l+h].mean()>.18:selected.append(key)
        entries.append((key+". "+"".join(words),l+h,t,l,t-h//3,l+ww,t+h//3))
    entries.append((NEXT,cx,cy,x,y,x+w,y+h))
    q=parse(entries,image.size)
    q.selected=tuple(selected)
    return entries,q,None

COUNTER=re.compile(r"^(单选题|多选题|判断题|单项选择题|多项选择题)\s*第?\s*(\d{1,4})\s*[/／]\s*(\d{1,4})\s*题?$")
ANALYSIS=re.compile(r"^(?:题[目巨][解認]析|试题解析|答案解析|参考(?:答|笞)(?:案|直|[:：])|正确答案|难度|解析[:：])")


class CounterError(ValueError):pass


def truth_word(text):
    text=unicodedata.normalize("NFKC",text).strip()
    match=BOOL.fullmatch(re.sub(r"^[ABab]\s*[.、:)]?\s*","",text))
    if match:return "正确" if match[1].upper() in ("正确","TRUE") else "错误"


def read_truth_row(image,y,h):
    # Windows OCR sometimes discards isolated short lines. Tile only this row,
    # including its label, so other options and the explanation cannot vote.
    from PIL import Image
    band=image.crop((0,max(0,y-h),min(image.width,7*h),min(image.height,y+h)))
    for scale in (1,1.5):
        tile=band.resize((round(126*scale),round(36*scale)))
        sample=Image.new("RGB",(max(440,3*tile.width),max(200,4*tile.height)),"white")
        for i in range(3):
            for j in range(4):sample.paste(tile,(i*tile.width,j*tile.height))
        votes=[]
        for text in asyncio.run(recognize(sample)).splitlines():
            word=truth_word(text)
            if word:votes.append(word)
        if len(set(votes))>1:return None
        if len(votes)>=2:return votes[0]


def judgment_rows(image,block,markers):
    (x1,y1,h1),(x2,y2,h2)=markers
    if abs(x1-x2)>max(h1,h2) or y2-y1<2*max(h1,h2):return block
    stem=[r for r in block if r[2]<y1-h1]
    if not stem:return block
    # Normalize the stem to a second text size when the engine split CJK radicals.
    if any(re.search("[亻扌氵阝艹]",r[0]) for r in stem):
        from PIL import Image
        from difflib import SequenceMatcher
        # Pitch is less sensitive to raster rounding than a thin circle outline.
        pitch=y2-y1
        unit=pitch*.375 if 2.4*h1<pitch<3*h1 else h1
        top=max(0,stem[0][4]-round(.83*round(unit)))
        bottom=y1-round(1.39*round(unit))
        if bottom>top:
            area=image.crop((0,top,image.width,bottom))
            size=(round(area.width*14.4/unit),round(area.height*14.4/unit))
            alt=normalized(asyncio.run(recognize(area.resize(size,Image.Resampling.BICUBIC),"bounds")))
            if len(alt)==len(stem):
                for i,(original,replacement) in enumerate(zip(stem,alt)):
                    a,b=original[0],replacement[0]
                    prefix=NUMBER.match(a)
                    if prefix and not NUMBER.match(b):b=prefix[0]+" "+b
                    if (re.search("[亻扌氵阝艹]",a) and not re.search("[亻扌氵阝艹]",b)
                            and SequenceMatcher(None,a,b).ratio()>.74 and len(b)>=len(a)-2):
                        stem[i]=(b,*original[1:])
    rows=[]
    for x,y,h in markers:
        words={truth_word(r[0]) for r in block if abs(r[2]-y)<h*.75}
        words.discard(None)
        if len(words)>1:return []
        word=next(iter(words)) if words else read_truth_row(image,y,h)
        if not word:return []
        rows.append((word,x,y,x-h//2,y-h//2,x+h//2,y+h//2))
    if rows[0][0]==rows[1][0]:return []
    text="".join(r[0] for r in stem)
    if text.endswith("("):text+=")"
    return [(text,*stem[0][1:])]+rows

def counter_next(image,stop):
    """Require a unique forward chevron, its mirrored partner and a matching label."""
    from PIL import Image
    width,height=image.size
    top=max(stop,int(.80*height))
    mask=(np.asarray(image.convert("L"))[top:]<215).astype("uint8")
    left,right=[],[]
    for c in cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
        x,y,w,h=cv2.boundingRect(c)
        if not (8<=h<=42 and .4*h<w<.78*h and y+top+1.5*h<=height):continue
        glyph=mask[y:y+h,x:x+w]
        centers=[np.nonzero(strip)[1] for strip in np.array_split(glyph,5)]
        if any(len(s)==0 for s in centers):continue
        a,b,d,e,f=[s.mean() for s in centers]
        if x<width*.27 and a>b>d<e<f and min(a,f)-d>w*.42:left.append((x,y,h))
        if .50*width<x<.78*width and a<b<d>e>f and d-max(a,f)>w*.42:right.append((x,y,w,h))
    if len(right)!=1:return None
    x,y,w,h=right[0]
    if not any(abs(ly-y)<h*.3 and abs(lh-h)<h*.3 for _,ly,lh in left):return None
    cx=x+w//2
    label=image.crop((cx-round(h*1.8),top+y+h+2,cx+round(h*1.8),min(height,top+y+round(2.5*h))))
    if label.height<6:return None
    sample=Image.new("RGB",(440,200),"white")
    for i in range(3):
        for j in range(5):sample.paste(label,(3+i*(label.width+6),3+j*(label.height+6)))
    words=asyncio.run(recognize(sample)).splitlines()
    if len(words)>=2 and all(s in ("下一","下一题","下一題") for s in words):
        return cx,top+y+h//2


def counter_card(image,rows,retry=True):
    """A single question with a persistent i/n heading and a separate explanation."""
    lines=normalized(rows)
    heads=[(i,COUNTER.fullmatch(r[0])) for i,r in enumerate(lines) if COUNTER.fullmatch(r[0])]
    if len(heads)!=1:return None
    index,m=heads[0]
    current,total=int(m[2]),int(m[3])
    if not 1<=current<=total:return None
    content=[r for r in lines[index+1:] if r[2]>lines[index][6]]
    end=next((i for i,r in enumerate(content) if ANALYSIS.match(r[0])),len(content))
    if end==len(content):return None
    stop=content[end][4]
    block=content[:end]
    if not block or any(SECTION.match(r[0]) for r in block):return None
    kind=KINDS.get(m[1],m[1])
    if not NUMBER.match(block[0][0]):block[0]=(f"{current}. "+block[0][0],*block[0][1:])
    markers=[]
    gray=np.asarray(image.convert("L"))
    for c in cv2.findContours((gray[:stop]<235).astype("uint8"),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0]:
        x,y,w,h=cv2.boundingRect(c)
        if x<image.width*.72 or y<=block[0][6] or not (12<=w<=60 and .82*w<=h<=1.2*w):continue
        if not .55<cv2.contourArea(c)/(w*h)<.84:continue
        cx,cy=x+w//2,y+h//2
        if not any(abs(cx-a)<5 and abs(cy-b)<5 for a,b,_ in markers):markers.append((cx,cy,h))
    markers.sort(key=lambda p:p[1])
    if kind=="判断题" and len(markers)==2:
        block=judgment_rows(image,block,markers)
    items=split(block,(image.width,stop),kind,bottom=True)
    if len(items)==1 and items[0].number==current:
        q=items[0].q
        targets=sorted(q.points,key=lambda k:q.points[k][1])
        if len(markers)==len(targets) and all(abs(q.points[k][1]-p[1])<p[2]*.65 for k,p in zip(targets,markers)):
            q.points={k:p[:2] for k,p in zip(targets,markers)}
        elif len(markers)>=2:
            items=[]
    if len(items)!=1 or items[0].number!=current:
        if retry:
            factor=18/markers[0][2] if markers else 1.25
            if abs(factor-1)<.06:factor=1.25
            scaled=image.resize((round(image.width*factor),round(image.height*factor)))
            extra=asyncio.run(recognize(scaled,"bounds"))
            mapped=[(s,*(round(v/factor) for v in coords)) for s,*coords in extra]
            recovered=counter_card(image,mapped,False)
            if recovered and recovered[1] and recovered[1].counter==(current,total):return recovered
        return [],None,CounterError(f"第 {current}/{total} 题选项未读全，未点击。")
    q.counter=(current,total)
    if current<total:
        nav=counter_next(image,stop)
        if nav:q.points["下一题"]=nav
    q.bounds=(0,lines[index][4],image.width,stop)
    return block,q,None
