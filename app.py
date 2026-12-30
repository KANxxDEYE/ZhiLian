import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from profiles import Profiles
from question import detect
import queue
import re
import unicodedata
import threading
from PIL import ImageTk, ImageChops
from capture import windows, grab, guard, click, ocr, u
from longpage import LongPage, locate
from solver import PRESETS, solve

BG, INK, BLUE = "#eef3f8", "#162d46", "#1264d6"
NEXT = "下一题"
BOX = "框选题目"


def check_image(image, size, box):
    if image.size != size:
        raise ValueError("窗口大小改变，请刷新预览并重新标定。")
    return image.crop(box)


def practice(hwnd, size, box, points, settings, vision, count, stop, log, show, scroll=False, scan_only=False, automatic=False, overlay=None):
    def pause(seconds=0):
        if stop.wait(seconds):
            raise ValueError("任务已停止。")
        if count or scroll:
            guard(hwnd)

    def read():
        pause()
        frame = grab(hwnd)
        pause()
        show(frame)
        return check_image(frame, size, box)

    if count or scroll:
        log("请在 4 秒内切换到题目窗口，按 F8 停止。")
        pause(4)
    if scroll:
        page = LongPage(hwnd,size,box,read,pause,log)
        previous = None
        for i in range(count or 1):
            log(f"第 {i+1} 题 · 正在滚动扫描…")
            full = page.scan()
            question = detect(full)
            text, found = question.text, question.points
            log(text)
            log("识别到的标记  " + "  ".join(found))
            if scan_only: return
            if previous is not None and not ImageChops.difference(previous,page.top).getbbox():
                raise ValueError("题目顶部没有变化，已停止。")
            previous = page.top
            labels = sorted(set(found)-{NEXT})
            if count and (len(labels)<2 or labels!=list("ABCDEFGH"[:len(labels)]) or
                          (i+1<count and NEXT not in found)):
                raise ValueError("无法连续识别选项或找不到下一题。")
            pause()
            answer, reason = solve(*settings, full.crop(question.bounds) if vision else None, "" if vision else text)
            pause()
            log(f"答案  {answer}    {reason}")
            if not count: return
            if not set(answer).issubset(found):
                raise ValueError("答案对应的选项未找到。")
            for key in sorted(answer,key=lambda k: found[k][1],reverse=True):
                page.choose(key,found,full)
            if i+1<count:
                page.choose(NEXT,found,full)
                pause(1.4)
        log("已完成设定题数。")
        return
    last = []
    for i in range(count or 1):
        image = read()
        if any(not ImageChops.difference(old, image).getbbox() for old in last):
            raise ValueError("题目未变化，已停止。")
        log(f"第 {i+1} 题 · 正在识别…")
        area = (0,0,*image.size)
        if automatic:
            q = detect(image)
            text, area = q.text, q.bounds
            points = {k:(x+box[0],y+box[1]) for k,(x,y) in q.points.items()}
            if overlay:
                overlay((tuple(v+box[j%2] for j,v in enumerate(area)),points))
            log(text)
            if scan_only: return
            if i+1<count and NEXT not in points:
                raise ValueError("未找到下一题，已停止。")
            if i and previous_text==text:
                raise ValueError("题目内容未变化，已停止。")
            previous_text=text
        else:
            text = "" if vision else ocr(image)
        if text and not automatic:
            log(text)
            if count:
                labels = set(re.findall(r"(?<![A-Z])([A-H])(?=[.、: )]|$)", unicodedata.normalize("NFKC", text).upper(), re.M))
                missing = set(points) - {NEXT} - labels
                if missing:
                    raise ValueError("OCR 未找到选项 " + "".join(sorted(missing)) + "，请改用视觉模型。")
        pause()
        answer, reason = solve(*settings, image.crop(area) if vision else None, "" if vision else text)
        pause()
        log(f"答案  {answer}    {reason}")
        if not count:
            return
        if any(a not in points for a in answer):
            raise ValueError("答案包含未标定的选项。")
        if ImageChops.difference(image.crop(area), read().crop(area)).getbbox():
            raise ValueError("等待回答时题目画面发生变化，已停止。")
        for a in answer:
            pause()
            click(hwnd, size, points[a])
            pause(.35)
        if i+1 < count:
            selected = read()
            if not ImageChops.difference(image, selected).getbbox():
                raise ValueError("未检测到选中效果，停止翻页。")
            pause(.3)
            click(hwnd, size, points[NEXT])
            pause(1.4)
            last = [image, selected]
    log("已完成设定题数。")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("知练  ·  WGC 刷题助手")
        self.geometry("1120x760")
        self.minsize(940, 705)
        self.configure(bg=BG)
        self.option_add("*Font", ("Microsoft YaHei UI", 10))
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", padding=6, foreground=INK, background="#e3edf9", borderwidth=0)
        style.map("TButton", background=[("active", "#cfdef1")])
        style.configure("Go.TButton", foreground="white", background=BLUE)
        style.map("Go.TButton", background=[("active", "#0a50b2")])
        self.events = queue.Queue()
        self.busy = False
        self.stop = threading.Event()
        self.frame = self.box = self.origin = None
        self.points = {}
        self.detected = None
        side = tk.Frame(self, bg="white", padx=18, pady=14)
        side.pack(side="left", fill="y")
        def label(s, big=False):
            tk.Label(side, text=s, bg="white", fg=INK, font=("Microsoft YaHei UI", 16 if big else 10, "bold")).pack(anchor="w", pady=(7,3))
        def field(s, values=None, secret=False):
            label(s)
            widget = ttk.Combobox(side, values=values, state="readonly", width=31) if values else ttk.Entry(side, width=33, show="*" if secret else "")
            widget.pack(fill="x", ipady=3)
            if values:
                widget.current(0)
            return widget
        label("知练   /   WGC", True)
        self.target = field("01   选择练习窗口", ["请选择"])
        self.target.bind("<<ComboboxSelected>>", self.clear)
        row = tk.Frame(side, bg="white")
        row.pack(fill="x", pady=6)
        for title, fn in [("刷新列表",self.refresh), ("获取预览",self.preview)]:
            ttk.Button(row, text=title, command=fn).pack(side="left", expand=True, fill="x", padx=1)
        self.provider = field("02   AI 服务", list(PRESETS))
        self.provider.bind("<<ComboboxSelected>>", self.preset)
        self.base = field("接口根地址")
        self.model = field("模型名称")
        self.key = field("API Key  ·  保存配置时加密", secret=True)
        self.address = tk.StringVar()
        self.base.config(textvariable=self.address)
        self.address.trace_add("write", lambda *_:self.key.delete(0,"end"))
        self.mode = field("发送给 AI 的内容", ["本地 OCR 文字", "题目截图（需视觉模型）"])
        self.count = field("03   自动练习题数（1–100）")
        self.count.insert(0,"1")
        ttk.Button(side, text="单题解析  ·  不点击", command=lambda:self.start(False), style="Go.TButton").pack(fill="x", pady=(12,5))
        ttk.Button(side, text="开始自动练习", command=lambda:self.start(True)).pack(fill="x")
        ttk.Button(side, text="停止   F8", command=self.stop.set).pack(fill="x", pady=5)
        right = tk.Frame(self, bg=BG, padx=18, pady=16)
        right.pack(fill="both", expand=True)
        profiles = tk.Frame(right,bg=BG)
        profiles.pack(fill="x",pady=(0,9))
        tk.Label(profiles,text="模型配置",bg=BG,fg=INK).pack(side="left")
        self.profile = ttk.Combobox(profiles,state="readonly",width=20)
        self.profile.pack(side="left",padx=6,expand=True,fill="x")
        self.profile.bind("<<ComboboxSelected>>", self.load_profile)
        ttk.Button(profiles,text="保存配置",command=self.save_profile).pack(side="left",padx=4)
        ttk.Button(profiles,text="删除",command=self.delete_profile).pack(side="left")
        bar = tk.Frame(right, bg=BG)
        bar.pack(fill="x")
        self.tool = ttk.Combobox(bar, state="readonly", values=[BOX,*"ABCDEFGH",NEXT], width=11)
        self.tool.current(0)
        self.tool.pack(side="left")
        ttk.Button(bar, text="清空标记", command=self.reset).pack(side="right")
        tk.Label(bar, text="可拖框限定范围，手动模式可标点", bg=BG, fg=INK).pack(side="left", padx=8)
        options = tk.Frame(right,bg=BG)
        options.pack(fill="x",pady=(8,0))
        self.layout = ttk.Combobox(options,values=["自动识别","长页滚动","手动标点"],state="readonly",width=12)
        self.layout.current(0)
        self.layout.pack(side="left")
        self.layout.bind("<<ComboboxSelected>>", self.reset)
        self.tool.config(state="disabled")
        ttk.Button(options,text="本地识别",command=lambda:self.start(False,True)).pack(side="right")
        tk.Label(options,text="自动模式无需框选，逐题定位",bg=BG,fg=INK).pack(side="left")
        self.canvas = tk.Canvas(right, bg="#dfe8f2", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, pady=10)
        self.canvas.bind("<Configure>", self.draw)
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.status = tk.Label(right, text="练习记录", bg=BG, fg=INK, anchor="w")
        self.status.pack(fill="x", pady=4)
        self.output = tk.Text(right, height=7, width=45, wrap="word", relief="flat", padx=12, pady=8, fg=INK, state="disabled")
        self.output.pack(fill="x")
        self.preset()
        self.refresh()
        try:
            self.store = Profiles()
            self.sync_profiles()
        except Exception:
            self.store = None
            self.log("模型配置读取失败，已保留原文件。可临时填写模型。")
        self.poll()

    def sync_profiles(self):
        self.profile["values"] = list(self.store.items)
        self.profile.set(self.store.active)
        if self.store.active:
            self.load_profile()
        else:
            self.preset()

    def load_profile(self, *_):
        name = self.profile.get()
        item = self.store.items[name]
        self.provider.set(item["provider"])
        self.address.set(item["base"])
        for entry,field in [(self.model,"model"),(self.key,"key")]:
            entry.delete(0,"end")
            entry.insert(0,item[field])
        self.mode.current(item["mode"])
        if name!=self.store.active:
            try:
                self.store.commit(self.store.items,name)
            except OSError:
                self.log("已加载配置，但无法记录上次选择。")

    def save_profile(self):
        if self.store is None: return self.log("配置文件不可用。")
        base,model,key = (w.get().strip() for w in (self.base,self.model,self.key))
        if not base or not model: return self.log("请先填写接口地址和模型名称。")
        name = simpledialog.askstring("保存配置","配置名称（同名会提示更新）",initialvalue=self.profile.get() or model,parent=self)
        if not name or not name.strip(): return
        name = name.strip()
        if name in self.store.items and not messagebox.askyesno("更新配置",f"覆盖「{name}」的模型和密钥？"): return
        try:
            self.store.save(name,dict(provider=self.provider.get(),base=base,model=model,key=key,mode=self.mode.current()))
            self.sync_profiles()
            self.log(f"已加密保存「{name}」。")
        except OSError:
            self.log("加密保存失败，请检查本机配置目录。")

    def delete_profile(self):
        name = self.profile.get()
        if not name or not messagebox.askyesno("删除配置",f"删除「{name}」及其保存的密钥？"): return
        try:
            self.store.remove(name)
            self.sync_profiles()
        except OSError:
            self.log("删除失败。")

    def preset(self, *_):
        self.profile.set("")
        self.key.delete(0,"end")
        for widget, value in zip([self.base,self.model],PRESETS[self.provider.get()]):
            widget.delete(0,"end")
            widget.insert(0,value)

    def refresh(self):
        if self.busy: return
        self.targets = windows()
        self.target["values"] = list(self.targets)
        self.target.set("")
        self.clear()

    def clear(self, *_):
        self.frame = None
        self.reset()

    def reset(self, *_):
        if self.busy: return
        self.detected = None
        self.points.clear()
        self.box = self.origin = None
        self.tool.current(0)
        self.draw()

    def draw(self, *_):
        c = self.canvas
        c.delete("all")
        w,h = c.winfo_width(), c.winfo_height()
        if self.frame is None:
            c.create_text(w/2,h/2,text="选择练习窗口后，点击「获取预览」",fill="#456789")
            return
        self.scale = s = min(w/self.frame.width,h/self.frame.height)
        self.photo = ImageTk.PhotoImage(self.frame.resize((max(1,int(self.frame.width*s)),max(1,int(self.frame.height*s)))))
        self.x, self.y = x,y = (w-self.photo.width())//2,(h-self.photo.height())//2
        c.create_image(x,y,image=self.photo,anchor="nw")
        if self.box:
            a,b,d,e = self.box
            c.create_rectangle(x+a*s,y+b*s,x+d*s,y+e*s,outline="#00bb90",width=3)
        if self.detected:
            (a,b,d,e), markers = self.detected
            c.create_rectangle(x+a*s,y+b*s,x+d*s,y+e*s,outline=BLUE,width=2)
        else:
            markers = self.points
        for name,(a,b) in markers.items():
            px, py = x+a*s,y+b*s
            c.create_oval(px-11,py-11,px+11,py+11,fill=BLUE,outline="white")
            c.create_text(px,py,text="→" if name==NEXT else name,fill="white")

    def coords(self,e):
        return tuple(max(0,min(limit-1,int(v/self.scale))) for v,limit in zip((e.x-self.x,e.y-self.y), self.frame.size))

    def press(self,e):
        if self.busy or self.frame is None: return
        if not (self.x<=e.x<self.x+self.photo.width() and self.y<=e.y<self.y+self.photo.height()): return
        self.detected = None
        if self.layout.current()!=2 or self.tool.get()==BOX:
            self.origin = self.coords(e)
        else:
            self.points[self.tool.get()] = self.coords(e)
            self.tool.current(min(9,self.tool.current()+1))
            self.draw()

    def drag(self,e):
        if self.origin:
            self.canvas.delete("drag")
            self.canvas.create_rectangle(self.x+self.origin[0]*self.scale,self.y+self.origin[1]*self.scale,e.x,e.y,outline=BLUE,width=2,tags="drag")

    def release(self,e):
        if self.origin:
            a,b = self.origin
            x,y = self.coords(e)
            self.origin = None
            if abs(x-a)>30 and abs(y-b)>30:
                self.box = min(a,x),min(b,y),max(a,x),max(b,y)
                self.tool.current(1 if self.layout.current()==2 else 0)
            self.draw()

    def log(self,s):
        self.output.config(state="normal")
        self.output.insert("end",s+"\n")
        self.output.see("end")
        self.output.config(state="disabled")

    def poll(self):
        if self.busy and u.GetAsyncKeyState(0x77) & 0x8000:
            self.stop.set()
            self.status.config(text="已请求停止，等待当前操作返回")
        while not self.events.empty():
            item = self.events.get()
            if item is None:
                self.busy = False
                self.target.config(state="readonly")
                self.layout.config(state="readonly")
                self.status.config(text="练习记录   /   空闲")
            elif isinstance(item,tuple):
                self.detected = item
                self.draw()
            elif isinstance(item,str):
                self.log(item)
            else:
                self.frame = item
                self.draw()
        self.after(50,self.poll)

    def work(self,fn):
        self.busy = True
        self.target.config(state="disabled")
        self.layout.config(state="disabled")
        self.stop.clear()
        self.status.config(text="运行中   /   F8 停止")
        def worker():
            try:
                fn()
            except BaseException as exc:
                self.events.put(f"停止 · {exc}")
            finally:
                self.events.put(None)
        threading.Thread(target=worker, daemon=True).start()

    def preview(self):
        if self.busy: return
        hwnd = self.targets.get(self.target.get())
        if not hwnd: return self.log("请先选择窗口。")
        self.clear()
        self.work(lambda:self.events.put(grab(hwnd)))

    def start(self,auto,scan_only=False):
        if self.busy: return
        scroll = self.layout.current()==1
        automatic = self.layout.current()==0 or (scan_only and not scroll)
        hwnd = self.targets.get(self.target.get())
        if not hwnd: return self.log("请先选择练习窗口。")
        if not self.box and not automatic: return self.log("请获取预览后框选区域。")
        self.detected=None
        if scroll and self.box[3]-self.box[1]<250:
            return self.log("请框选至少 250 像素高的滚动区域。")
        n = 0
        if auto:
            try:
                n = int(self.count.get())
                if not 1<=n<=100: raise ValueError()
            except ValueError:
                return self.log("请输入 1 到 100 的整数。")
        if automatic and not scan_only:
            if not messagebox.askokcancel("自动识别","将自动提取题干与选项并发给所选模型，请确保窗口内只有一道题且无私人信息。" + ("将自动移动鼠标并点击，请在 4 秒内切到目标窗口，F8 停止。" if auto else "本次不点击。")): return
        if auto and not scroll and not automatic:
            if not {"A","B"}.issubset(self.points) or (n>1 and NEXT not in self.points):
                return self.log("请标定所有选项，多题时还需要标定「下一题」。")
            a,b,d,e = self.box
            if any(not (a<=x<d and b<=y<e) for k,(x,y) in self.points.items() if k!=NEXT):
                return self.log("选项标记应在题目框内。")
            if not messagebox.askokcancel("自动练习",f"将移动鼠标并点击最多 {n} 道题。仅适用于选项位置固定、手动翻页的练习。\n确认后请在 4 秒内切到目标窗口，F8 停止。"): return
        if scroll:
            action = "只在本地扫描" if scan_only else ("发送拼接区域给 AI 并自动点击" if auto else "发送拼接区域给 AI，不点击")
            if not messagebox.askokcancel("长页滚动",f"会从页面顶部滚至底部，{action}。请确认整条滚动区域仅包含一道练习题，且没有私人信息。确认后 4 秒内切换到目标窗口。F8 停止。"): return
        settings = tuple(w.get().strip() for w in (self.base,self.model,self.key))
        vision = self.mode.current()==1
        box = self.box
        size = self.frame.size if self.frame else None
        points = self.points.copy()
        def run():
            actual = size if box else grab(hwnd).size
            practice(hwnd,actual,box or (0,0,*actual),points,settings,vision,n,self.stop,
                     self.events.put,self.events.put,scroll,scan_only,automatic,self.events.put)
        self.work(run)


if __name__ == "__main__":
    import sys
    root = App()
    if "--self-test" in sys.argv:
        root.update()
        hwnd = u.GetAncestor(root.winfo_id(),2)
        results = []
        def test():
            try:
                text, _ = locate(grab(hwnd))
                results.append("WGC" in text.upper() or "练" in text)
            except Exception:
                results.append(False)
        def check():
            if results:
                root.destroy()
            else:
                root.after(100,check)
        root.after(500,lambda:threading.Thread(target=test,daemon=True).start())
        root.after(600,check)
        root.after(18000,root.destroy)
        root.mainloop()
        sys.exit(0 if results==[True] else 2)
    root.mainloop()




