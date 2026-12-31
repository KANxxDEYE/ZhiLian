import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
from urllib.error import HTTPError, URLError
from PIL import ImageTk, Image, ImageDraw
import smart
from capture import u, windows, grab, ocr
from profiles import Profiles
from solver import PRESETS, models, chat

BG="#F1F4F2"
CARD="#FFFFFF"
BOX="#F6F8F7"
EDGE="#DCE5E0"
TEXT="#182E2B"
MUTED="#607570"
MINT="#096A56"
BLUE="#14715F"
RED="#BB4242"
TINT="#E2F3EB"
HOVER="#075342"
FONT="Microsoft YaHei UI"


def panel(parent,bg=CARD,pad=0):
    return tk.Frame(parent,bg=bg,padx=pad,pady=pad)


def card(parent,pad=18):
    frame=panel(parent,CARD,pad)
    # Mask only the corners so normal Tk geometry and keyboard focus still work.
    if not hasattr(parent,"corners"):
        tile=Image.new("RGB",(96,96),parent["bg"])
        ImageDraw.Draw(tile).rounded_rectangle((0,0,95,95),48,fill=CARD)
        corner=tile.crop((0,0,48,48)).resize((12,12),Image.Resampling.LANCZOS)
        parent.corners=[ImageTk.PhotoImage(corner.rotate(i*90)) for i in range(4)]
    for img,anchor in zip(parent.corners,("nw","sw","se","ne")):
        tk.Label(frame,image=img,bd=0,padx=0,pady=0).place(
            relx=int("e" in anchor),rely=int("s" in anchor),anchor=anchor,bordermode="outside")
    return frame


def label(parent,text="",color=TEXT,size=10,bold=False,**kw):
    return tk.Label(parent,text=text,bg=parent["bg"],fg=color,font=(FONT,-size-4,"bold" if bold else "normal"),anchor="w",**kw)


def button(parent,text,fn,primary=False,**kw):
    bg=MINT if primary else "#EAF1EE"
    fg=CARD if primary else TEXT
    b=tk.Button(parent,text=text,command=fn,bg=bg,fg=fg,bd=0,highlightthickness=0,
                relief="flat",cursor="hand2",font=(FONT,-14,"bold"),padx=12,pady=7,disabledforeground="#7c8da6",
                activebackground=HOVER if primary else "#DBE9E3",activeforeground=fg,**kw)
    b.bind("<Enter>",lambda _:b.config(bg=b["activebackground"]) if b["state"]=="normal" else None)
    b.bind("<Leave>",lambda _:b.config(bg=bg))
    return b


def combo(parent,items=(),width=20,editable=False):
    c=ttk.Combobox(parent,values=items,width=width,state="normal" if editable else "readonly",font=(FONT,-14))
    if items: c.current(0)
    return c


def entry(parent,**kw):
    return tk.Entry(parent,highlightthickness=1,highlightbackground=EDGE,highlightcolor=MINT,bg=BOX,fg=TEXT,insertbackground=MINT,relief="flat",font=(FONT,-14),**kw)


def output(parent,height):
    t=tk.Text(parent,bg=parent["bg"],fg=TEXT,relief="flat",wrap="char",width=10,height=height,
              font=(FONT,-14),spacing3=4,state="disabled",selectbackground="#C6E9DB",selectforeground=TEXT)
    t.pack(fill="both",expand=True)
    bar=ttk.Scrollbar(parent,command=t.yview)
    def scroll(lo,hi):
        bar.set(lo,hi)
        if float(lo)>0 or float(hi)<1:
            if not bar.winfo_manager():bar.pack(side="right",before=t,fill="y")
        elif bar.winfo_manager():bar.pack_forget()
    t.config(yscrollcommand=scroll,highlightthickness=0,bd=0)
    return t


def write(t,s,append=False):
    t.config(state="normal")
    if not append: t.delete("1.0","end")
    t.insert("end",s)
    if append:t.see("end")
    else:t.yview_moveto(0)
    t.config(state="disabled")


def switch(parent,text,var):
    row=panel(parent)
    row.pack(fill="x",pady=3)
    caption=label(row,text,TEXT,10,cursor="hand2")
    caption.pack(side="left")
    icons=[]
    for active in (False,True):
        im=Image.new("RGB",(152,88),CARD)
        d=ImageDraw.Draw(im)
        d.rounded_rectangle((0,4,151,83),40,fill=MINT if active else "#B9C8C3")
        x=83 if active else 11
        d.ellipse((x,15,x+57,72),fill=CARD)
        icons.append(ImageTk.PhotoImage(im.resize((38,22),Image.Resampling.LANCZOS)))
    control=tk.Checkbutton(row,image=icons[0],selectimage=icons[1],variable=var,indicatoron=False,
                           bd=0,highlightthickness=1,highlightbackground=CARD,highlightcolor=MINT,
                           bg=CARD,activebackground=CARD,selectcolor=CARD,cursor="hand2",takefocus=True)
    control.icons=icons
    control.pack(side="right")
    caption.bind("<Button-1>",lambda _:control.invoke())
    return control


def heading(parent,text,icon,tone=BLUE):
    row=panel(parent)
    row.pack(fill="x",pady=(0,10))
    c=tk.Canvas(row,width=21,height=21,highlightthickness=0,bg=CARD)
    c.pack(side="left",padx=(0,8))
    if icon=="screen":
        c.create_rectangle(2,3,18,15,outline=tone,width=2)
        c.create_line(6,18,14,18,fill=tone,width=2)
    elif icon=="sliders":
        for y,x in [(5,7),(11,15),(17,9)]:
            c.create_line(1,y,20,y,fill=tone,width=2)
            c.create_oval(x-3,y-3,x+3,y+3,fill=tone,outline=CARD)
    elif icon=="log":
        c.create_line(1,11,5,11,8,4,12,17,15,10,20,10,fill=tone,width=2)
    elif icon=="answer":
        c.create_oval(2,2,19,19,outline=tone,width=2)
        c.create_line(6,10,10,14,16,7,fill=tone,width=2)
    else:
        for y in (5,11,17):
            c.create_line(2,y,5,y,fill=tone,width=2)
            c.create_line(8,y,19,y,fill=tone,width=2)
    label(row,text,TEXT,12,True).pack(side="left")
    return row


def link(parent,text,fn):
    return tk.Button(parent,text=text,command=fn,bg=parent["bg"],fg=BLUE,bd=0,padx=3,pady=0,
                     cursor="hand2",font=(FONT,-13),activebackground=parent["bg"],activeforeground=MINT)


class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        icon=Image.new("RGBA",(128,128),(0,0,0,0))
        ink=ImageDraw.Draw(icon)
        ink.polygon([(0,28),(28,0),(127,0),(127,99),(99,127),(0,127)],fill=MINT)
        ink.line([(28,36),(95,36),(33,92),(100,92)],fill=CARD,width=14,joint="curve")
        self.brand=ImageTk.PhotoImage(icon)
        self.iconphoto(True,self.brand)
        self.title("知练  4.0   ·   智能练习台")
        self.configure(bg=BG)
        self.geometry(f"{min(1260,self.winfo_screenwidth()-30)}x{min(820,self.winfo_screenheight()-80)}")
        self.minsize(1000,650)
        self.started=None
        self.zoom=None
        self.option_add("*TCombobox*Listbox.background",BOX)
        self.option_add("*TCombobox*Listbox.foreground",TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground",MINT)
        style=ttk.Style(self)
        style.theme_use("clam")
        style.configure("TCombobox",fieldbackground=BOX,background=BOX,foreground=TEXT,arrowcolor=MINT,
                        lightcolor=EDGE,darkcolor=EDGE,bordercolor=EDGE,padding=8)
        style.map("TCombobox",bordercolor=[("focus",MINT),("active","#A3C6B8")],background=[("active",TINT)],fieldbackground=[("readonly",BOX)],foreground=[("readonly",TEXT)],
                  selectbackground=[("readonly",BOX)],selectforeground=[("readonly",TEXT)])
        style.configure("Vertical.TScrollbar",background=EDGE,troughcolor=CARD,arrowcolor=MUTED,
                        lightcolor=CARD,darkcolor=CARD,bordercolor=CARD,arrowsize=10)
        self.events=queue.Queue()
        self.busy=False
        self.stop=threading.Event()
        self.preview=None
        self.data=None
        try:self.store=Profiles()
        except Exception:self.store=None
        head=panel(self)
        head.pack(fill="x")
        logo=tk.Canvas(head,width=38,height=38,bg=CARD,highlightthickness=0)
        logo.pack(side="left",padx=(24,10),pady=14)
        logo.create_polygon(0,9,9,0,38,0,38,29,29,38,0,38,fill=MINT)
        logo.create_line(9,11,28,11,10,27,29,27,fill=CARD,width=4)
        label(head,"知练",TEXT,18,True).pack(side="left")
        label(head,"V4.0",MUTED,8,True).pack(side="left",padx=(8,30))
        self.nav=[]
        self.lines=[]
        for i,name in enumerate(("练习工作台","模型中心")):
            tab=panel(head)
            tab.pack(side="left",fill="y",padx=16)
            line=tk.Frame(tab,height=3,bg=CARD)
            line.pack(side="bottom",fill="x")
            b=tk.Button(tab,text=name,command=lambda n=i:self.page(n),bg=CARD,fg=MUTED,bd=0,padx=4,
                        font=(FONT,-15,"bold"),cursor="hand2",activebackground=CARD,activeforeground=MINT)
            b.pack(expand=True,fill="y")
            self.nav.append(b)
            self.lines.append(line)
        self.state_label=label(head,"●   就绪",MINT,10,True)
        self.state_label.config(bg=TINT,padx=12,pady=5)
        self.state_label.pack(side="right",padx=(14,20))
        self.elapsed=label(head,"00:00",MUTED,11)
        self.elapsed.config(font=("Consolas",-15))
        self.elapsed.pack(side="right")
        label(head,"用时",MUTED,9).pack(side="right",padx=8)
        self.after(500,self.clock_tick)
        self.pages=[panel(self,BG,14),panel(self,BG,14)]
        self.home()
        self.manager()
        self.refresh()
        self.sync()
        self.page(0)
        self.protocol("WM_DELETE_WINDOW",self.close)
        self.after(60,self.poll)

    def close(self):
        self.stop.set()
        self.destroy()

    def page(self,n):
        if self.busy:return
        for i,(p,b) in enumerate(zip(self.pages,self.nav)):
            p.pack_forget()
            b.config(fg=MINT if n==i else MUTED)
            self.lines[i].config(bg=MINT if n==i else CARD)
        self.pages[n].pack(fill="both",expand=True)

    def clock_tick(self):
        if self.started is not None:
            minutes,seconds=divmod(int(time.monotonic()-self.started),60)
            self.elapsed.config(text=f"{minutes:02d}:{seconds:02d}")
        self.after(500,self.clock_tick)

    def home(self):
        p=self.pages[0]
        rail=card(p,18)
        rail.pack(side="left",fill="y",padx=(0,12))
        rail.config(width=282)
        rail.pack_propagate(False)
        row=heading(rail,"练习设置","sliders",MINT)

        self.start_btn=button(rail,"▶    开始练习",lambda:self.start("auto"),True)
        self.start_btn.config(font=(FONT,-16,"bold"),pady=10)
        self.start_btn.pack(side="bottom",fill="x",pady=(8,0))
        row=panel(rail)
        row.pack(side="bottom",fill="x")
        self.scan_btn=button(row,"本地识别",lambda:self.start("scan"))
        self.solve_btn=button(row,"只看解析",lambda:self.start("solve"))
        self.scan_btn.pack(side="left",expand=True,fill="x",padx=(0,4))
        self.solve_btn.pack(side="right",expand=True,fill="x",padx=(4,0))
        row=panel(rail)
        row.pack(fill="x",pady=(0,4))
        label(row,"目标窗口",MUTED,9).pack(side="left")
        link(row,"刷新窗口",self.refresh).pack(side="right")
        self.target=combo(rail,width=18)
        self.target.pack(fill="x")
        self.target.bind("<<ComboboxSelected>>",self.peek)
        row=panel(rail)
        row.pack(fill="x",pady=(10,4))
        label(row,"解题模型",MUTED,9).pack(side="left")
        link(row,"管理模型",lambda:self.page(1)).pack(side="right")
        self.active=combo(rail,width=16)
        self.active.pack(fill="x")
        self.active.bind("<<ComboboxSelected>>",self.activate)
        self.notice=label(rail,"",MUTED,9)
        self.notice.pack(fill="x",pady=(4,9))
        row=panel(rail)
        row.pack(fill="x")
        label(row,"练习题数",TEXT,10).pack(side="left")
        self.count=combo(row,["1","5","10","20","50","100"],6,True)
        self.count.pack(side="right")
        self.count.bind("<<ComboboxSelected>>",self.reset_progress)
        self.count.bind("<KeyRelease>",self.reset_progress)
        tk.Frame(rail,bg=EDGE,height=1).pack(fill="x",pady=8)
        self.direct=tk.BooleanVar(value=True)
        self.background=tk.BooleanVar(value=False)
        self.fill=tk.BooleanVar(value=True)
        self.switches=[switch(rail,name,var) for name,var in (
            ("优先读取标准控件",self.direct),("网页后台模式",self.background),("自动填写文字答案",self.fill))]
        self.hint=label(rail,"",MUTED,9,justify="left",padx=10,pady=8)
        self.hint.config(bg=BOX)
        self.hint.pack(fill="x",pady=(4,0))
        for var in (self.background,self.direct,self.fill):
            var.trace_add("write",self.mode_hint)

        body=panel(p,BG)
        body.pack(fill="both",expand=True)
        banner=card(body,14)
        banner.pack(fill="x",pady=(0,12))
        self.progress=label(banner,"练习进度     0 / 1",TEXT,11,True)
        self.progress.pack(side="left",padx=(2,16))
        self.source=label(banner,"自动识别",BLUE,9,True,padx=10,pady=4)
        self.source.config(bg=TINT)
        self.source.pack(side="right",padx=(16,0))
        track=panel(banner,EDGE)
        track.config(height=6)
        track.pack(side="left",expand=True,fill="x")
        self.bar=tk.Frame(track,bg=MINT)
        self.bar.place(relwidth=0,relheight=1)
        self.mode_hint()
        history=card(body,14)
        history.pack(side="bottom",fill="x",pady=(12,0))
        row=heading(history,"运行记录","log",MINT)
        link(row,"清空",lambda:write(self.history,"")).pack(side="right")
        label(row,"F8  停止练习",MUTED,9).pack(side="right",padx=16)
        self.history=output(history,3)
        self.history.tag_configure("time",foreground=MUTED,font=("Consolas",-14))
        self.history.tag_configure("warn",foreground=RED)
        self.history.tag_configure("ok",foreground=MINT)
        right=panel(body,BG)
        right.pack(side="right",fill="y",padx=(12,0))
        right.config(width=326)
        right.pack_propagate(False)

        answer=card(right,16)
        answer.pack(side="bottom",fill="x",pady=(12,0))
        row=heading(answer,"参考答案","answer",MINT)
        link(row,"复制",self.copy_answer).pack(side="right")
        self.answer_text=""
        self.result=label(answer,"—",MINT,18,True)
        self.result.pack(fill="x",pady=(0,5))
        self.reason=output(answer,4)
        def fit_columns(event):
            right.config(width=max(270,min(415,int(event.width*.37))))
            short=event.height<635
            self.reason.config(height=2 if short else 3)
            self.history.config(height=2 if short else 3,spacing3=2 if short else 4)
            self.question.config(font=(FONT,-14 if short else -15),spacing3=2 if short else 6)
            self.question.tag_configure("stem",font=(FONT,-14 if short else -16,"bold"),spacing3=4 if short else 9)
            problem.config(pady=10 if short else 16)
            self.notice.pack_configure(pady=(2,4) if short else (6,14))
            rail.config(pady=13 if short else 20)
            self.hint.config(pady=3 if short else 10)
            answer.config(pady=10 if short else 16)
        body.bind("<Configure>",fit_columns)
        self.reason.config(fg=MUTED)
        write(self.reason,"解题后可查看答案和解析。")
        problem=card(right,16)
        problem.pack(fill="both",expand=True)
        heading(problem,"题目内容","list")
        self.question=output(problem,4)
        self.question.config(font=(FONT,-15),spacing3=6,fg=MUTED)
        self.question.tag_configure("stem",foreground=TEXT,font=(FONT,-16,"bold"),spacing3=9)
        write(self.question,"选择窗口后，点击「本地识别」\n预览题干和选项。")
        stage=card(body,14)
        stage.pack(fill="both",expand=True)
        title=heading(stage,"窗口预览","screen")
        link(title,"放大预览",self.enlarge).pack(side="right")
        self.canvas=tk.Canvas(stage,bg=BOX,highlightthickness=0)
        self.canvas.pack(fill="both",expand=True)
        self.canvas.bind("<Configure>",self.draw)
        self.canvas.bind("<Double-Button-1>",self.enlarge)
        self.canvas.bind("<Button-1>",self.open_picker)
        self.canvas.config(takefocus=True)
        self.canvas.bind("<Return>",lambda _:self.enlarge() if self.preview else self.open_picker())
        self.log("就绪。选择练习窗口后即可本地识别。")

    def reset_progress(self,*_):
        if self.busy:return
        try:count=int(self.count.get())
        except ValueError:return
        if 1<=count<=100:
            self.progress.config(text=f"练习进度     0 / {count}")
            self.bar.place_configure(relwidth=0)

    def mode_hint(self,*_):
        mode="网页后台" if self.background.get() else "控件优先" if self.direct.get() else "WGC 视觉"
        self.source.config(text=mode)
        line="后台可自动切题，请勿最小化。" if self.background.get() else "前台模式，请保持目标窗口可见。"
        self.hint.config(text=line+"\n"+("仅填空白答题框，不自动交卷。" if self.fill.get() else "文字填写已关闭，不自动交卷。"))

    def copy_answer(self):
        if not self.answer_text:return self.log("暂时没有可复制的答案。")
        self.clipboard_clear()
        self.clipboard_append(self.answer_text)
        self.log("已复制答案。")

    def open_picker(self,*_):
        if not self.preview and not self.busy and self.target.get() not in self.targets:
            self.refresh()
            self.target.focus_set()
            self.target.event_generate("<Down>")

    def enlarge(self,*_):
        if not self.preview:return self.log("请选择有预览画面的窗口。")
        if self.zoom and self.zoom.winfo_exists():
            self.zoom.lift()
            return
        z=self.zoom=tk.Toplevel(self,bg=BOX)
        z.title("知练  ·  窗口预览")
        z.geometry(f"{int(self.winfo_screenwidth()*.8)}x{int(self.winfo_screenheight()*.8)}")
        z.bind("<Escape>",lambda _:z.destroy())
        self.large=tk.Canvas(z,bg=BOX,highlightthickness=0)
        self.large.pack(fill="both",expand=True)
        self.large.bind("<Configure>",self.draw)

    def draw(self,*_):
        self.render(self.canvas)
        if self.zoom and self.zoom.winfo_exists():self.render(self.large)

    def landscape(self,c,w,h):
        if w<10 or h<10:return
        # Scale the skyline with the panel, keeping type at native resolution.
        c.config(bg="#F2F8F5")
        x=w//2
        sky=min(h*.42,190)
        base=h-sky
        def ridge(color,points):
            coords=[(int(a*w),int(base+b*sky)) for a,b in points]
            c.create_polygon(coords[0],*coords,coords[-1],(w,h),(w,h),(0,h),(0,h),fill=color,smooth=True,splinesteps=24)
        r=int(min(32,sky*.18))
        sx,sy=int(w*.74),int(base+.32*sky)
        c.create_oval(sx-r,sy-r,sx+r,sy+r,fill="#F6B26E",outline="")
        ridge("#D4E8DF",[(0,.28),(.15,.10),(.27,.35),(.39,.15),(.57,.53),(.76,.28),(.94,.50),(1,.29)])
        ridge("#ACD4C4",[(0,.40),(.18,.52),(.30,.32),(.52,.73),(.66,.49),(.84,.60),(1,.26)])
        ridge("#71AF9D",[(0,.32),(.20,.47),(.48,.86),(.66,.72),(.81,.55),(1,.47)])
        ridge("#388775",[(0,.89),(.30,.88),(.55,.95),(.8,.68),(1,.55)])
        ridge("#186655",[(0,.53),(.18,.64),(.35,.94),(.68,1.03),(1,.8)])
        for a,b,size in ((.20,.03,6),(.25,.1,4),(.31,-.04,5)):
            cx,cy=int(w*a),int(base+b*sky)
            c.create_line(cx-size,cy-2,cx,cy+1,cx+size,cy-2,fill="#488578",width=2)
        y=int(base*.48)
        if self.busy or self.target.get() in self.targets:
            c.create_text(x,y,text="正在练习" if self.busy else "已选择窗口",font=(FONT,-18,"bold"),fill=TEXT)
            c.create_text(x,y+34,text="暂无窗口画面",font=(FONT,-13),fill=MUTED)
            c.config(cursor="")
            return
        if h>330:
            c.create_text(x,y-48,text="从一个窗口开始",font=(FONT,-21,"bold"),fill=TEXT)
        c.create_text(x,y-13,text="支持浏览器和桌面应用",font=(FONT,-13),fill=MUTED)
        c.create_rectangle(x-83,y+12,x+83,y+52,fill=MINT,outline="",tags="choose")
        c.create_text(x,y+32,text="＋   选择练习窗口",font=(FONT,-14,"bold"),fill=CARD)
        c.tag_bind("choose","<Enter>",lambda _:c.itemconfig("choose",fill=HOVER))
        c.tag_bind("choose","<Leave>",lambda _:c.itemconfig("choose",fill=MINT))

    def render(self,c):
        c.delete("all")
        w,h=c.winfo_width(),c.winfo_height()
        c.config(cursor="hand2")
        if not self.preview:
            self.landscape(c,w,h)
            return
        c.config(bg=BOX)
        im,q=self.preview
        scale=min(w/im.width,h/im.height)
        photo=im.resize((max(1,int(im.width*scale)),max(1,int(im.height*scale))),Image.Resampling.BILINEAR)
        c.photo=ImageTk.PhotoImage(photo)
        x,y=(w-photo.width)//2,(h-photo.height)//2
        c.create_image(x,y,image=c.photo,anchor="nw")
        if q:
            for name,(a,b) in q.points.items():
                px,py=x+a*scale,y+b*scale
                radius=10 if len(name)<=1 or name=="下一题" else 17
                c.create_oval(px-radius,py-10,px+radius,py+10,fill=MINT,outline=BG)
                c.create_text(px,py,text="→" if name=="下一题" else name,fill=BG,font=(FONT,-13,"bold"))

    def manager(self):
        p=self.pages[1]
        side=card(p,20)
        side.config(width=282)
        side.pack_propagate(False)
        side.pack(side="left",fill="y",padx=(0,14))
        label(side,"已保存的模型",TEXT,13,True).pack(fill="x",pady=(0,16))
        button(side,"＋   新建配置",self.new).pack(side="bottom",fill="x",pady=(14,0))
        self.saved=tk.Listbox(side,bg=CARD,fg=TEXT,highlightthickness=0,selectbackground=TINT,
                              selectforeground=MINT,font=(FONT,-15),bd=0,width=24,exportselection=False,activestyle="none")
        self.empty_models=label(side,"还没有保存的模型",MUTED,10)
        self.saved.pack(fill="both",expand=True)
        self.saved.bind("<<ListboxSelect>>",self.edit)
        form=card(p,24)
        form.pack(fill="both",expand=True)
        label(form,"模型配置",TEXT,17,True).pack(fill="x")
        label(form,"支持 Chat Completions 兼容接口。密钥使用当前 Windows 用户加密保存。",MUTED,9).pack(fill="x",pady=(4,16))
        grid=panel(form)
        grid.pack(fill="x")
        grid.columnconfigure(1,weight=1)
        self.addr=tk.StringVar()
        self.name=entry(grid)
        self.provider=combo(grid,list(PRESETS))
        self.base=entry(grid,textvariable=self.addr)
        self.key=entry(grid,show="•")
        self.model=combo(grid,editable=True)
        self.input=combo(grid,["文字模型   ·   仅发送本地 OCR 文字","视觉模型   ·   发送完整内容区截图或长图"])
        self.addr.trace_add("write",lambda *_:self.reset_key())
        self.provider.bind("<<ComboboxSelected>>",self.preset)
        for i,(name,widget) in enumerate(zip(("配置名称","服务商","接口根地址","API Key","模型 ID","输入类型"),
                                            (self.name,self.provider,self.base,self.key,self.model,self.input))):
            label(grid,name,MUTED).grid(row=i,column=0,sticky="w",padx=(0,18))
            widget.grid(row=i,column=1,sticky="ew",pady=4,ipady=7 if type(widget) is tk.Entry else 0)
        button(grid,"获取列表",lambda:self.probe(True)).grid(row=4,column=2,padx=(8,0))
        self.feedback=label(form,"",MINT,10,wraplength=550,justify="left")
        self.feedback.pack(fill="x",pady=8)
        self.feedback.config(bg=BOX,padx=12,pady=7)
        buttons=panel(form)
        buttons.pack(fill="x")
        button(buttons,"保存并使用",self.save,True).pack(side="left")
        button(buttons,"测试连接",lambda:self.probe(False)).pack(side="left",padx=8)
        remove=button(buttons,"删除配置",self.delete)
        remove.config(fg=RED,activeforeground=RED)
        remove.pack(side="right")
        label(form,"测试连接会发送一条简短请求，视觉模式附带测试色块，可能产生少量费用。",MUTED,9).pack(fill="x",pady=8)
        self.new()

    def reset_key(self):
        self.key.delete(0,"end")
        self.model["values"]=()

    def preset(self,*_):
        addr,model=PRESETS[self.provider.get()]
        self.addr.set(addr)
        self.model.set(model)

    def new(self):
        if self.busy:return
        self.saved.selection_clear(0,"end")
        self.name.delete(0,"end")
        self.provider.current(0)
        self.input.current(0)
        self.preset()
        self.feedback.config(text="填写配置名，保存后即可在工作台切换。",fg=MUTED)

    def edit(self,*_):
        if self.busy or not self.saved.curselection():return
        name=self.saved.get(self.saved.curselection()[0])
        item=self.store.items[name]
        self.name.delete(0,"end")
        self.name.insert(0,name)
        self.provider.set(item["provider"])
        self.addr.set(item["base"])
        self.model.set(item["model"])
        self.key.insert(0,item["key"])
        self.input.current(item["mode"])
        self.feedback.config(text="更改名称可另存为新配置。",fg=MUTED)

    def sync(self):
        if self.store is None:
            self.log("无法读取配置文件，原文件已保留。")
            return
        self.saved.delete(0,"end")
        names=list(self.store.items)
        if names:self.empty_models.pack_forget()
        else:self.empty_models.pack(before=self.saved,fill="x")
        self.active["values"]=names
        self.active.set(self.store.active or "先添加模型")
        for name in names:self.saved.insert("end",name)
        if names:
            self.saved.selection_set(names.index(self.store.active))
            self.edit()
        else:self.new()
        self.data=self.store.items.get(self.store.active)
        self.notice.config(text=("控件文字 / 视觉截图" if self.data["mode"] else "仅发送题目文字") if self.data else "本地识别无需配置")

    def activate(self,*_):
        if self.busy or not self.store:return
        try:self.store.commit(self.store.items,self.active.get())
        except OSError:self.log("无法保存上次选择。")
        self.sync()

    def fields(self):
        return dict(provider=self.provider.get(),base=self.addr.get().strip(),model=self.model.get().strip(),
                    key=self.key.get().strip(),mode=self.input.current())

    def save(self):
        if self.busy or not self.store:return
        name=self.name.get().strip()
        data=self.fields()
        if not name or not data["model"] or not data["base"]:
            return self.feedback.config(text="请填写配置名称、接口根地址和模型 ID。",fg=RED)
        if name in self.store.items and not messagebox.askyesno("更新配置",f"更新「{name}」及密钥？"):return
        try:
            self.store.save(name,data)
            self.sync()
            self.page(0)
            self.log("已启用模型配置  "+name)
        except OSError:self.feedback.config(text="保存失败，请检查本地目录权限。",fg=RED)

    def delete(self):
        if self.busy or not self.store:return
        name=self.name.get().strip()
        if name in self.store.items and messagebox.askyesno("删除配置",f"删除「{name}」及密钥？"):
            try:
                self.store.remove(name)
                self.sync()
            except OSError:self.feedback.config(text="无法更新本地配置。",fg=RED)

    def probe(self,listing):
        if self.busy:return
        data=self.fields()
        self.feedback.config(text="正在请求接口…",fg=MUTED)
        def perform():
            if listing:
                return models(data["base"],data["key"])
            image=Image.new("RGB",(128,128),"green") if data["mode"] else None
            start=time.monotonic()
            chat(data["base"],data["model"],data["key"],"请仅回复 OK",image,timeout=30)
            return f"模型已响应   ·   {time.monotonic()-start:.2f} 秒"
        def work():
            result=perform()
            self.emit("probe",(data,result))
        self.work(work,True)

    def log(self,s):
        t=self.history
        t.config(state="normal")
        t.insert("end",time.strftime("%H:%M:%S   "),"time")
        tag="warn" if any(x in s for x in ("失败","异常","无法","未点击","已停止","不一致")) else "ok" if "完成" in s else ""
        t.insert("end",s+"\n",tag)
        t.see("end")
        t.config(state="disabled")

    def refresh(self):
        if self.busy:return
        self.targets=windows()
        self.target["values"]=list(self.targets)
        if self.target.get() not in self.targets:
            self.target.set("请选择练习窗口")
            self.preview=None
            self.draw()

    def peek(self,*_):
        if self.busy:return
        hwnd=self.targets.get(self.target.get())
        if hwnd:
            self.preview=None
            self.draw()
            self.mode_hint()
            self.reset_progress()
            self.result.config(text="—")
            self.answer_text=""
            write(self.reason,"")
            write(self.question,"")
            def preview():
                try:
                    image=grab(hwnd)
                    self.emit("peek",(hwnd,image))
                except BaseException:
                    self.emit("log","暂时无法预览，请还原目标窗口。")
            threading.Thread(target=preview,daemon=True).start()

    def cancel(self):
        if self.busy:
            self.stop.set()
            self.state_label.config(text="●   停止中",fg=RED)

    def start(self,action):
        if self.busy:return
        hwnd=self.targets.get(self.target.get())
        if not hwnd:return self.log("请先选择练习窗口。")
        if not self.data and action!="scan":
            self.page(1)
            return
        try:
            count=int(self.count.get()) if action=="auto" else 1
            if not 1<=count<=100:raise ValueError()
        except ValueError:return self.log("题数请输入 1 到 100 的整数。")
        background=self.background.get()
        if not background:
            if u.IsIconic(hwnd):u.ShowWindow(hwnd,9)
            u.SetForegroundWindow(hwnd)
        self.result.config(text="—")
        self.answer_text=""
        write(self.reason,"")
        write(self.question,"")
        self.log("仅本机识别" if action=="scan" else "使用配置  "+self.active.get())
        profile=dict(self.data or {},allow_fill=self.fill.get(),direct=self.direct.get(),background=background)
        self.bar.place_configure(relwidth=0)
        self.progress.config(text=f"练习进度     0 / {count}")
        self.source.config(text="正在检测")
        def run():
            if not background and u.GetForegroundWindow()!=hwnd:
                self.emit("log","请在 8 秒内切到目标窗口，获得焦点后自动开始。")
                for i in range(80):
                    if self.stop.wait(.1):raise ValueError("已停止。")
                    if u.GetForegroundWindow()==hwnd:break
                else:raise ValueError("目标窗口未在前台，未执行操作。")
            smart.run(hwnd,profile,count,action,self.stop,self.emit)
        self.work(run)

    def emit(self,key,value):
        self.events.put((key,value))

    def running_controls(self,running):
        for b in (self.scan_btn,self.solve_btn,*self.switches):
            b.config(state="disabled" if running else "normal")
        color=RED if running else MINT
        self.start_btn.config(text="停止练习    F8" if running else "▶    开始练习",bg=color,
                              activebackground="#983434" if running else HOVER,
                              command=self.cancel if running else lambda:self.start("auto"))
        self.start_btn.bind("<Leave>",lambda _:self.start_btn.config(bg=color))

    def work(self,fn,probe=False):
        self.stop.clear()
        self.busy=True
        self.started=time.monotonic()
        self.elapsed.config(text="00:00")
        self.running_controls(True)
        if not self.preview:self.draw()
        for widget in (self.target,self.active,self.count):widget.config(state="disabled")
        self.state_label.config(text="●   处理中",fg=BLUE,bg=TINT)
        def worker():
            try:
                fn()
                status="已完成"
            except smart.Finished as exc:
                self.emit("log",str(exc))
                status="已结束"
            except BaseException as exc:
                if isinstance(exc,HTTPError):msg=f"HTTP {exc.code}，请检查地址、密钥或额度。"
                elif isinstance(exc,(URLError,TimeoutError)):msg="连接失败，请检查服务地址与网络。"
                elif isinstance(exc,(KeyError,TypeError,IndexError)):msg="模型输出格式不符合要求。"
                else:msg=str(exc)[:180] or "无法完成操作。"
                self.emit("error" if probe else "log",msg)
                status="已停止"
            self.emit("done",status)
        threading.Thread(target=worker,daemon=True).start()

    def poll(self):
        if self.busy and u.GetAsyncKeyState(0x77)&0x8000:self.cancel()
        while not self.events.empty():
            k,v=self.events.get()
            if k=="done":
                self.busy=False
                self.started=None
                self.running_controls(False)
                if not self.preview:self.draw()
                self.state_label.config(text="●   "+v,fg=RED if v=="已停止" else MINT,bg="#FDE9E6" if v=="已停止" else TINT)
                for widget in (self.target,self.active):widget.config(state="readonly")
                self.count.config(state="normal")
            elif k=="source":self.source.config(text=v)
            elif k=="state":self.state_label.config(text="●   "+v)
            elif k=="peek":
                if not self.busy and self.targets.get(self.target.get())==v[0]:
                    self.preview=(v[1],None)
                    self.draw()
            elif k=="preview":
                self.preview=v
                self.draw()
            elif k=="log":self.log(v)
            elif k=="question":
                self.answer_text=""
                self.result.config(text="—")
                write(self.reason,"")
                write(self.question,v)
                self.question.tag_add("stem","1.0","1.end")
            elif k=="answer":
                short=len(v[0])<=8 and "\n" not in v[0]
                self.answer_text=v[0]
                self.result.config(text=v[0] if short else "文字答案")
                write(self.reason,v[1] if short else v[0]+"\n\n"+v[1])
            elif k=="progress":
                self.progress.config(text=f"练习进度     {v[0]} / {v[1]}")
                self.bar.place_configure(relwidth=min(1,max(0,v[0]/max(1,v[1]))))
            elif k=="error":self.feedback.config(text=v,fg=RED)
            elif k=="probe":
                data,res=v
                if self.fields()!=data:
                    self.feedback.config(text="配置已修改，请重新测试。",fg=MUTED)
                elif isinstance(res,list):
                    self.model["values"]=res
                    if self.model.get() not in res:self.model.current(0)
                    self.feedback.config(text=f"已获取 {len(res)} 个模型，请在模型 ID 下拉框中选择。",fg=MINT)
                else:self.feedback.config(text=res,fg=MINT)
        self.after(60,self.poll)


if __name__=="__main__":
    root=Studio()
    if "--self-test" in sys.argv:
        root.update()
        hwnd=u.GetAncestor(root.winfo_id(),2)
        result=queue.Queue()
        def check():
            try:
                import native_quiz
                if not native_quiz.HELPER.is_file():return result.put(3)
                if not ocr(grab(hwnd)):return result.put(4)
                data=native_quiz.helper(hwnd)
                result.put(0 if isinstance(data,dict) and "nodes" in data else 5)
            except Exception as e:
                if sys.stderr:print(e,file=sys.stderr)
                result.put(6)
        def finish():
            if result.empty():
                root.after(90,finish)
                return
            root.page(1)
            root.update_idletasks()
            root.code=result.get() if root.key.winfo_ismapped() and root.model.winfo_ismapped() else 7
            root.quit()
        root.after(600,lambda:threading.Thread(target=check,daemon=True).start())
        root.after(700,finish)
        root.mainloop()
        root.destroy()
        sys.exit(root.code)
    root.mainloop()


