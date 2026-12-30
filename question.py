import asyncio
from dataclasses import dataclass
import re
import unicodedata
from capture import recognize

NEXT = "下一题"
LABEL = re.compile(r"^[○◯□●◎·☐〇厂口O]*\s*[(【\[]?([A-H])(?:[.、:）)】\]\s]+|$)", re.I)
START = re.compile(r"^(?:第?\d+(?:/\d+)?[题.、)]|\d+/\d+|[【(\[]?(?:单选|多选|选择题|阅读理解|不定项))")
NOISE = re.compile(r"^(?:[○◯□●◎·☐〇O厂√口]|上一题|收藏|标记|反馈|答题卡|返回|提交|交卷|提交答案|确认答案|查看解析|剩余时间.*|\d+:\d+(?::\d+)?)$",re.I)


@dataclass
class Question:
    text: str
    points: dict
    bounds: tuple


def parse(rows, size):
    lines = []
    for raw, x, y, l, t, r, b in rows:
        s = unicodedata.normalize("NFKC",raw).strip()
        if not s or NOISE.fullmatch(s) or re.search(r"https?://|www\.",s,re.I):
            continue
        lines.append((s,x,y,l,t,r,b))
    lines.sort(key=lambda row:(row[2],row[1]))
    points = {}
    labels = []
    for row in lines:
        s,x,y,*_ = row
        match = LABEL.match(s)
        key = match[1].upper() if match else NEXT if s.upper().strip("→>》 ") in ("下一题","下题","NEXT") else None
        if not key: continue
        if key in points:
            raise ValueError(f"发现重复的 {key}，请缩小到单道题。")
        points[key] = (x,y)
        if key!=NEXT:
            labels.append((key,row,match.end()))
    labels.sort(key=lambda item:item[0])
    if len(labels)<2 or [k for k,_,_ in labels]!=list("ABCDEFGH"[:len(labels)]):
        raise ValueError("未找到连续的 A、B 等选项。可框选单道题重试或切换手动模式。")
    top = min(row[4] for _,row,_ in labels)
    left = min(row[3] for _,row,_ in labels)
    height = max(12, max(row[6]-row[4] for _,row,_ in labels))
    stem = [row for row in lines if row[2]<top and row[5]>=left-2*height and row[0].upper() not in ("NEXT",NEXT,"下题")]
    starts = [i for i,row in enumerate(stem) if START.match(row[0])]
    if starts:
        stem = stem[starts[0]:]
    else:
        for i in range(len(stem)-1,0,-1):
            if stem[i][4]-stem[i-1][6]>3*height:
                stem = stem[i:]
                break
    if not stem:
        raise ValueError("没有识别到题干，请检查题目是否完整显示。")
    chosen = list(stem)
    values = {}
    for key,row,end in labels:
        values[key] = [row[0][end:]]
        chosen.append(row)
    for row in lines:
        s,x,y,*_ = row
        if row in chosen or y<top or y>=points.get(NEXT,(0,size[1]))[1] or re.match(r"^(?:参考答案|正确答案|解析[:：]|版权所有|Copyright)",s):
            continue
        candidates = [(p[2],p[1],key) for key,p,_ in labels if p[2]<=y+height*.45 and p[1]<=x+height]
        if candidates:
            _,_,key=max(candidates)
            values[key].append(s)
            chosen.append(row)
    if any(not "".join(v).strip() for v in values.values()):
        raise ValueError("存在空选项，请检查 OCR 或使用手动截图模式。")
    if NEXT not in points and size[1]-max(row[6] for row in chosen)<max(18,height):
        raise ValueError("选项接近画面底部，可能未显示完整，请切换长页滚动或扩大框选范围。")
    text = "题干  " + "\n".join(row[0] for row in stem)
    text += "\n" + "\n".join(f"{k}. {''.join(v)}" for k,v in values.items())
    pad = 14
    box = (max(0,min(row[3] for row in chosen)-pad),max(0,min(row[4] for row in chosen)-pad),
           min(size[0],max(row[5] for row in chosen)+pad),min(size[1],max(row[6] for row in chosen)+pad))
    return Question(text,points,box)


def detect(image):
    return parse(asyncio.run(recognize(image,"bounds")),image.size)


