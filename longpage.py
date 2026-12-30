import asyncio
import time
import re
import unicodedata
import cv2
import numpy as np
from PIL import Image, ImageChops
from capture import click, position, recognize, wheel

NEXT = "下一题"


class AlignmentError(ValueError):
    pass


def gray_pair(before, after):
    if before.size != after.size:
        raise ValueError("滚动时窗口尺寸发生变化。")
    return tuple(np.asarray(im.convert("L")) for im in (before,after))


def stationary(a,b):
    """Allow small repaints and isolated widgets, not a moving text column."""
    h,w=a.shape
    margin=min(24,w//12)
    mask=cv2.absdiff(a,b)[:,margin:w-margin]>15
    count=mask.sum()
    if count<max(12,mask.size*.00018):
        return True
    if count>mask.size*.045:
        return False
    ys,xs=np.nonzero(mask)
    return (np.ptp(ys)<h*.16 and np.ptp(xs)<w*.32) or (
        np.ptp(ys)<h*.105 and (ys.max()<h*.16 or ys.min()>h*.84))


def shift(before, after):
    """Vote on vertical translation using independent textured tiles."""
    a,b=gray_pair(before,after)
    h,w=a.shape
    if np.array_equal(a,b):
        return 0
    margin=min(24,w//12)
    a,b=a[:,margin:w-margin],b[:,margin:w-margin]
    height=max(12,min(48,h//12))
    limit=int(h*.68)
    votes={}
    bands=np.linspace(0,a.shape[1],5,dtype=int)
    for col,(l,r) in enumerate(zip(bands,bands[1:])):
        src=a[:,l:r]
        dst=b[:,l:r]
        for y in range(h-height,0,-height):
            tile=src[y:y+height]
            if tile.std()<3 or np.mean(cv2.absdiff(tile,dst[y:y+height]))<.45:
                continue
            start=max(0,y-limit)
            scores=cv2.matchTemplate(dst[start:y+height],tile,cv2.TM_CCOEFF_NORMED).ravel()
            best=int(scores.argmax())
            delta=y-start-best
            if not delta or scores[best]<.85 or scores[best]<scores[-1]+.03:
                continue
            # A repeated row or button border cannot establish motion by itself.
            if np.count_nonzero(scores>=scores[best]-.012)>4:
                continue
            votes.setdefault(delta,[]).append((col,y,float(scores[best])))
    ranked=sorted(votes.items(),key=lambda item:len(item[1]),reverse=True)
    for index,(delta, matches) in enumerate(ranked):
        spread=max(y for _,y,_ in matches)-min(y for _,y,_ in matches)
        if len(matches)<2 or (spread<height and len(matches)<3):
            continue
        if len(matches)<3 and min(s for _,_,s in matches)<.96:
            continue
        if index+1<len(ranked) and len(ranked[index+1][1])==len(matches):
            break
        if index and len(ranked[index-1][1])==len(matches):
            continue
        return delta
    if stationary(*gray_pair(before,after)):
        return 0
    raise AlignmentError("没有找到可靠的重叠内容。请放大窗口或降低鼠标滚轮每次滚动的行数。")


def stable_view(before,after):
    return stationary(*gray_pair(before,after))


def content_insets(image):
    """Find strong, full-width separators near the edges for an OCR retry."""
    gray=np.asarray(image.convert("L"))
    count=min(len(gray)//5,160)
    def inset(edge):
        diff=cv2.absdiff(edge[:-1],edge[1:])
        positions=np.flatnonzero((diff>22).mean(axis=1)>.88)
        return int(positions[-1]+1) if len(positions) else 0
    return inset(gray[:count]),inset(gray[::-1][:count])


def align_label(full,view,x,y,local):
    # Chromium may round the same scroll position to adjacent device pixels.
    left,right=max(0,x-9),min(view.width,x+85)
    if y<7 or y>full.height-7 or local<7 or local>view.height-7:
        return None
    expected=np.asarray(full.crop((left,y-7,right,y+7)).convert("L"))
    start,end=max(0,local-14),min(view.height,local+14)
    actual=np.asarray(view.crop((left,start,right,end)).convert("L"))
    if expected.std()<3:
        return None
    scores=cv2.matchTemplate(actual,expected,cv2.TM_CCOEFF_NORMED).ravel()
    best=int(scores.argmax())
    if scores[best]<.92:
        return None
    return start+best+7


def stitch(frames,offsets):
    # Cut inside the overlap. Only the first header and final footer survive.
    w,h=frames[0].size
    full=Image.new("RGB",(w,h+offsets[-1]))
    seams=[0]+[(a+b+h)//2 for a,b in zip(offsets,offsets[1:])]+[full.height]
    for im,offset,top,end in zip(frames,offsets,seams,seams[1:]):
        full.paste(im.crop((0,top-offset,w,end-offset)),(0,top))
    return full


def locate(image):
    lines = asyncio.run(recognize(image, True))
    points = {}
    for text,x,y in lines:
        s = unicodedata.normalize("NFKC", text).strip().upper()
        match = re.match(r"^[○◯□●◎·]*([A-H])(?:[.、:)\s]|$)", s)
        key = match[1] if match else NEXT if s.strip("→>》 ") in ("下一题","下题","NEXT") else None
        if key:
            if key in points:
                raise ValueError(f"存在重复的「{key}」，请确保每页仅一道题。")
            points[key] = (x,y)
    return "\n".join(row[0] for row in lines), points


class LongPage:
    def __init__(self, hwnd, size, box, read, pause, log):
        self.hwnd, self.size = hwnd, size
        self.x, self.y, right, bottom = box
        width,height=right-self.x,bottom-self.y
        self.anchors=[(self.x+int(width*fx),self.y+int(height*fy))
                      for fx,fy in ((.50,.53),(.27,.60),(.78,.48))]
        self.anchor=self.anchors[0]
        self.stride=1
        self.unit=None
        self.delay=.40
        self.deadline=None
        self.complete=None
        self.heading=None
        self.start_visible=False
        self.read, self.pause, self.log = read, pause, log

    def step(self, direction):
        self.pause()
        wheel(self.hwnd, self.size, self.anchor, direction)
        self.pause(self.delay)
        return self.read()

    def check_time(self):
        self.pause()
        if self.deadline and time.monotonic()>self.deadline:
            raise ValueError("页面持续变化，未能确定题目边界。请将题干移到可见区域后重试。")

    def adapt(self,height,delta,amount):
        # Measure pixels per notch on this particular scroll container.
        if delta<=0: return
        unit=delta/amount
        if self.unit and unit<self.unit*.45:
            return  # a clipped final step is not a new calibration
        self.unit=unit if self.unit is None else .65*self.unit+.35*unit
        target=height*(.24 if self.complete else .3)
        self.stride=max(1,min(4,round(target/self.unit)))

    def move(self, view, direction, distance=None):
        self.check_time()
        amount=self.stride
        if distance is not None and self.unit:
            amount=min(amount,max(1,round(distance/self.unit)))
        after=self.step(direction*amount)
        for wait in (.22,.45,None):
            try:
                delta=shift(view,after) if direction==1 else shift(after,view)
                self.adapt(view.height,delta,amount)
                return after,delta
            except AlignmentError:
                if wait is None:
                    if amount==1: raise
                    # Undo an overshoot only when we can verify the original view.
                    back=self.step(-direction*amount)
                    if not stable_view(view,back): raise
                    self.stride=1
                    self.unit=None
                    self.log("页面滚动跨度变大，改用单格重新测量。")
                    return self.move(back,direction,distance)
                self.delay=min(.8,self.delay+.08)
                self.log("等待滚动动画稳定，重新对齐…")
                self.pause(wait)
                after=self.read()

    def scan(self):
        self.at_bottom=False
        self.recognition=None
        self.deadline=time.monotonic()+100
        self.pause()
        self.stride,self.unit=1,None
        position(self.hwnd,self.size,self.anchor)
        self.pause(.25)
        view=self.read()
        # A visible question heading is a better starting point than the site header.
        if not self.start_visible:
            while True:
                self.check_time()
                up=self.step(-self.stride)
                if stable_view(view,up):
                    view=up
                    break
                try:
                    self.adapt(view.height,shift(up,view),self.stride)
                except AlignmentError:
                    self.stride=1
                view=up
                if self.heading and self.heading(view):
                    break
        self.top=view
        self.offset=0
        self.stride=1
        self.unit=None
        # Keep only finished strips, not dozens of full-resolution windows.
        strips=[]
        consumed=0
        alternatives=iter(a for a in self.anchors if a!=self.anchor)
        def assembled():
            full=Image.new("RGB",(view.width,self.offset+view.height))
            y=0
            for band in strips:
                full.paste(band,(0,y))
                y+=band.height
            full.paste(view.crop((0,consumed,view.width,view.height)),(0,y))
            return full
        while True:
            after,delta=self.move(view,1)
            if not delta:
                if not self.offset and self.complete:
                    # The wheel may be over a fixed sidebar, not the quiz panel.
                    anchor=next(alternatives,None)
                    if anchor:
                        self.anchor=anchor
                        position(self.hwnd,self.size,self.anchor)
                        self.pause(.2)
                        view=self.read()
                        self.top=view
                        continue
                self.at_bottom=True
                view=after
                break
            if self.offset+delta+view.height>min(18000,32_000_000//view.width):
                raise ValueError("页面仍在延伸，未找到本题结尾。请将当前题干移至窗口顶部后重试。")
            cut=(view.height+delta)//2
            strips.append(view.crop((0,consumed,view.width,cut)))
            consumed=cut-delta
            self.offset+=delta
            view=after
            if len(strips)==1:
                self.log(f"已测量当前页面，首步 {delta} 像素，后续按实际位移调节。")
            if self.complete and self.complete(view,assembled):
                self.log("已找到本题结尾，停止下滑。")
                break
        self.view=view
        self.deadline=None
        full=assembled()
        self.log(f"已拼接 {len(strips)+1} 帧 · {full.width} × {full.height}")
        return full

    def choose(self, key, points, full):
        x,y = points[key]
        view = self.read()
        if not stable_view(view,self.view):
            raise ValueError("等待期间页面已变化。")
        visited=set()
        self.deadline=time.monotonic()+75
        while True:
            self.check_time()
            if self.offset in visited:
                raise ValueError("选项被固定栏遮挡，请调整窗口大小。")
            visited.add(self.offset)
            local=y-self.offset
            if 6 <= local < view.height-6:
                aligned=align_label(full,view,x,y,local)
                if aligned is not None:
                    self.offset=y-aligned
                    break
                if view.height*.27<local<view.height*.73:
                    raise ValueError("选项位置已变化。")
            direction = -1 if local < view.height//2 else 1
            after,delta = self.move(view,direction,abs(local-view.height//2))
            if not delta:
                raise ValueError("无法滚动至选项。")
            self.offset += direction*delta
            view = after
        self.deadline=None
        local = y-self.offset
        self.pause()
        click(self.hwnd,self.size,(self.x+x,self.y+local))
        self.pause(.35)
        if key != NEXT:
            position(self.hwnd,self.size,self.anchor)
            self.pause(.25)
            self.view = self.read()
            region=(0,max(0,local-45),view.width,min(view.height,local+45))
            if not ImageChops.difference(view.crop(region),self.view.crop(region)).getbbox():
                raise ValueError(f"点击 {key} 后无选中效果，已停止。")



