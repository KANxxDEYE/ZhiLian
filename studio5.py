"""ZhiLian 5 desktop. Workers send plain data; only the GUI thread touches Qt."""
from collections import Counter
import queue
import sys
import threading
import time
from urllib.error import HTTPError, URLError
from PIL import Image
from capture import windows, grab, ocr, u
import smart
from solver import PRESETS, models, chat
from profiles import Profiles
from PySide6.QtCore import Qt, QTimer, QSize, QSettings
from PySide6.QtGui import QPixmap, QImage, QIcon
from PySide6.QtWidgets import (QApplication,QWidget,QStackedWidget,QSpinBox,QProgressBar,
    QComboBox,QLineEdit,QListWidget,QFormLayout,QMessageBox,QDialog,QSizePolicy,QFrame)
from glass import (Backdrop,Glass,NavigationRail,Stepper,Selector,Picker,Switch,Preview,layout,row,button,label,output,
                   logo,icon,BLUE,MUTED,STYLE)

def line(vertical=False):
    item=QFrame()
    item.setStyleSheet("background:rgba(90,121,169,48)")
    if vertical:item.setFixedWidth(1)
    else:item.setFixedHeight(1)
    return item

def tool(symbol,tip,fn):
    b=button("",fn,"flat")
    b.setToolTip(tip)
    b.setAccessibleName(tip)
    b.setIcon(icon(symbol))
    b.setIconSize(QSize(23,23))
    return b

def page_card(pad=22):
    card=Glass(178)
    return card,layout(card,pad=pad,gap=12)

def fit(w):
    w.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    return w

class Studio(Backdrop):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("知练 5.3.1")
        self.setWindowIcon(QIcon(logo()))
        self.setMinimumSize(940,610)
        room=self.screen().availableGeometry()
        self.resize(min(1260,room.width()-42),min(790,room.height()-60))
        self.prefs=QSettings("ZhiLian","Studio5")
        self.events=queue.Queue()
        self.stop=threading.Event()
        self.busy=False
        self.started=None
        self.zoom=None
        self.serial=0
        self.answer=""
        self.data=None
        try:self.store=Profiles()
        except Exception:self.store=None
        root=layout(self,True,16,18)
        self.rail=rail=NavigationRail()
        rail.setFixedWidth(208)
        root.addWidget(rail)
        left=layout(rail,pad=14,gap=7)
        top=row(left)
        top.setContentsMargins(9,10,0,18)
        mark=label()
        mark.setPixmap(logo().scaled(44,44,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        top.addWidget(mark)
        top.addWidget(label("知练",25,weight=700))
        top.addStretch()
        self.tabs=[]
        self.names=["练习台","模型中心","练习记录","偏好设置"]
        for i,glyph in enumerate(["\ue70f","\ue81e","\ue81c","\ue713"]):
            b=button("  "+self.names[i],lambda _,n=i:self.page(n),"nav")
            b.setCheckable(True)
            b.setFixedHeight(45)
            b.setIconSize(QSize(25,25))
            self.tabs.append((b,glyph))
            if i<3:left.addWidget(b)
        left.addSpacing(9)
        left.addWidget(line())
        left.addSpacing(9)
        left.addWidget(label("  练习设置",13,MUTED,600))
        self.count=Stepper()
        self.count.setRange(1,100)
        self.count.setFixedWidth(81)
        self.switches=[]
        for i,name in enumerate(["练习题数","控件优先","网页后台","自动填写"]):
            r=row(left)
            r.setContentsMargins(6,4,5,4)
            r.addWidget(label(name,15))
            r.addStretch()
            if not i:r.addWidget(self.count)
            else:
                s=Switch(name,i!=2)
                s.setToolTip(["优先读取标准控件","仅适用当前网页，保持窗口未最小化","仅填写空白文字答题框"][i-1])
                self.switches.append(s)
                r.addWidget(s)
                s.toggled.connect(self.mode)
        self.direct,self.background,self.fill=self.switches
        left.addStretch()
        self.hint=label("",12,MUTED)
        self.hint.setWordWrap(True)
        self.hint.setContentsMargins(6,0,4,4)
        left.addWidget(self.hint)
        left.addWidget(self.tabs[-1][0])
        rail.attach([b for b,_ in self.tabs])
        rail.highlight.connect(self.highlight_tab)
        rail.dropped.connect(self.page)
        body=layout(gap=13)
        root.addLayout(body,1)
        header=row(body,14)
        header.setContentsMargins(8,4,12,2)
        self.title=label("",30,weight=700)
        header.addWidget(self.title)
        header.addStretch()
        self.status=label("",14)
        header.addWidget(self.status)
        self.time=label("00:00",16)
        header.addWidget(line(True))
        header.addWidget(self.time)
        self.stack=QStackedWidget()
        body.addWidget(self.stack,1)
        self.home()
        self.manager()
        self.records()
        self.settings()
        self.page(0)
        self.sync()
        self.refresh()
        self.mode()
        self.set_status("就绪")
        self.log("选择练习窗口后，点击「本地识别」检查题目。")
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(60)

    def page(self,i):
        if self.busy and i!=self.stack.currentIndex():return
        self.stack.setCurrentIndex(i)
        self.rail.select(i)
        self.title.setText(self.names[i])
        self.highlight_tab(i)

    def highlight_tab(self,i):
        for index,(tab,glyph) in enumerate(self.tabs):
            tab.setChecked(i==index)
            tab.setIcon(icon(glyph,BLUE if i==index else "#334761"))

    def home(self):
        home=QWidget()
        self.stack.addWidget(home)
        main=layout(home,gap=14)
        toolbar=Glass(117,26)
        main.addWidget(toolbar)
        bar=layout(toolbar,True,8,6)
        self.window=Picker("选择练习窗口")
        self.model=Picker("添加解题模型")
        self.refresh_btn=tool("\ue72c","刷新窗口",self.refresh)
        bar.addWidget(self.refresh_btn)
        bar.addWidget(self.window,6)
        bar.addWidget(line(True))
        bar.addWidget(tool("\ue950","管理模型",lambda:self.page(1)))
        bar.addWidget(self.model,4)
        self.model.empty.connect(lambda:self.page(1))
        self.window.windows=True
        self.window.opening.connect(self.refresh)
        self.window.empty.connect(lambda:self.log("没有找到可用窗口，请先打开练习页面。"))
        self.window.activated.connect(self.peek)
        self.model.activated.connect(self.activate)
        cards=row(main,14)
        main.setStretch(1,1)
        stage,box=page_card(18)
        cards.addWidget(stage,57)
        head=row(box)
        head.addWidget(label("窗口预览",19,weight=700))
        head.addStretch()
        self.source=label("",12,MUTED)
        head.addWidget(self.source)
        head.addWidget(tool("\ue740","放大预览",self.enlarge))
        self.preview=Preview()
        self.preview.clicked.connect(self.pick)
        self.preview.setToolTip("点击选择窗口或放大画面")
        box.addWidget(self.preview,1)
        self.latest=fit(label("",13,MUTED))
        box.addWidget(self.latest)
        result,box=page_card(18)
        box.setSpacing(8)
        cards.addWidget(result,43)
        r=row(box)
        r.addWidget(label("✧",23,BLUE,700))
        r.addWidget(label("题目解析",19,weight=700))
        r.addStretch()
        box.addWidget(line())
        self.question=output(16)
        self.question.setPlaceholderText("本地识别后，在这里查看题干和选项。")
        box.addWidget(self.question,6)
        r=row(box)
        r.addWidget(label("参考答案",14,MUTED))
        r.addStretch()
        r.addWidget(tool("\ue8c8","复制答案",self.copy))
        self.result=fit(label("—",24,BLUE,700))
        box.addWidget(self.result)
        box.addWidget(line())
        box.addWidget(label("解析",14,MUTED))
        self.reason=output()
        self.reason.setPlaceholderText("点击「只看解析」获取解题思路。")
        box.addWidget(self.reason,4)
        dock=Glass(124,29)
        main.addWidget(dock)
        bar=layout(dock,True,12,10)
        self.progress=label("",14,weight=600)
        bar.addWidget(self.progress)
        self.bar=QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.setMinimumWidth(28)
        bar.addWidget(self.bar,1)
        self.scan=button("本地识别",lambda:self.start("scan"))
        self.solve=button("只看解析",lambda:self.start("solve"))
        self.go=button("▶   开始练习",self.toggle,"main")
        for b in (self.scan,self.solve,self.go):bar.addWidget(b)
        self.count.valueChanged.connect(lambda n:self.set_progress(0,n))
        self.set_progress(0,1)

    def manager(self):
        host=QWidget()
        self.stack.addWidget(host)
        split=layout(host,True,gap=14)
        saved,box=page_card(16)
        split.addWidget(saved,3)
        box.addWidget(label("已保存的模型",17,weight=600))
        self.saved=QListWidget()
        self.saved.setMinimumWidth(100)
        self.saved.currentTextChanged.connect(self.edit)
        box.addWidget(self.saved)
        box.addWidget(button("＋   新建配置",self.new))
        form,box=page_card(20)
        split.addWidget(form,7)
        box.addWidget(label("连接配置",19,weight=700))
        desc=label("密钥由当前 Windows 用户加密保存。测试连接可能产生费用。",13,MUTED)
        desc.setWordWrap(True)
        box.addWidget(desc)
        grid=QFormLayout()
        grid.setSpacing(10)
        grid.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        box.addLayout(grid)
        self.name=QLineEdit()
        self.provider=Selector()
        self.provider.addItems(list(PRESETS))
        self.base=QLineEdit()
        self.key=QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.model_id=Selector()
        self.model_id.setEditable(True)
        self.model_id.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.input=Selector()
        self.input.addItems(["文字模型 · 仅发送题目文字","视觉模型 · 可能发送完整截图或长图"])
        self.input.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        group=layout(horizontal=True)
        group.addWidget(self.model_id,1)
        group.addWidget(button("获取列表",lambda:self.probe(True)))
        self.base.textChanged.connect(self.key.clear)
        self.base.textChanged.connect(self.model_id.clear)
        self.provider.activated.connect(self.preset)
        for title,widget in zip(["配置名称","服务商","接口根地址","API Key","模型 ID","输入类型"],
                                 [self.name,self.provider,self.base,self.key,group,self.input]):
            grid.addRow(title,widget)
        self.feedback=label("",13,MUTED)
        self.feedback.setWordWrap(True)
        box.addWidget(self.feedback)
        box.addStretch()
        r=row(box,6)
        r.addWidget(button("保存并使用",self.save,"main"))
        r.addWidget(button("测试连接",lambda:self.probe(False)))
        r.addStretch()
        remove=button("删除配置",self.delete,"flat")
        remove.setStyleSheet("QPushButton#flat{color:#c43a49;}")
        r.addWidget(remove)
        self.new()

    def records(self):
        card,box=page_card()
        self.stack.addWidget(card)
        r=row(box)
        r.addWidget(label("本次运行",18,weight=700))
        r.addStretch()
        r.addWidget(button("清空记录",self.clear_log))
        self.history=output()
        self.history.setMaximumBlockCount(1500)
        box.addWidget(self.history)
        box.addWidget(label("记录仅保留在本次会话中，关闭应用后清除。",13,MUTED))

    def settings(self):
        card,box=page_card()
        self.stack.addWidget(card)
        box.addWidget(label("显示与预览",19,weight=700))
        for name,key in [("在预览中标出选项位置","markers"),("显示最近一条运行记录","latest")]:
            r=row(box)
            r.addWidget(label(name,15))
            r.addStretch()
            s=Switch(name,self.prefs.value(key,True,type=bool))
            s.toggled.connect(lambda on,k=key:self.preference(k,on))
            r.addWidget(s)
            box.addWidget(line())
        self.latest.setVisible(self.prefs.value("latest",True,type=bool))
        box.addWidget(label("使用提示",17,weight=600))
        for msg in ["按 F8 停止练习，已经发出的模型请求可能稍后才返回。",
                    "网页后台模式需要保持当前练习标签页选中，窗口不能最小化。",
                    "视觉模型可能收到整个窗口内容区或长图，请提前移开敏感信息。",
                    "仅用于允许自动化的练习页面。程序不会主动交卷。"]:
            t=label(msg,14,MUTED)
            t.setWordWrap(True)
            box.addWidget(t)
        box.addStretch()
        box.addWidget(label("知练   /   5.3.1",13,MUTED))

    def preference(self,key,on):
        self.prefs.setValue(key,on)
        if key=="latest":self.latest.setVisible(on)
        else:self.paint_points()

    def mode(self):
        bg=self.background.isChecked()
        self.source.setText("网页后台" if bg else "控件优先" if self.direct.isChecked() else "WGC 视觉")
        self.hint.setText(("保持当前标签页选中" if bg else "请保持练习窗口可见")+"\nF8 停止练习")

    def set_progress(self,n,total):
        self.progress.setText(f"  练习进度    {n} / {total}  ")
        self.bar.setRange(0,max(1,total))
        self.bar.setValue(n)

    def set_status(self,text,bad=False):
        self.status.setText("●   "+text)
        self.status.setStyleSheet("font-size:14px;color:"+("#bd3542" if bad else BLUE if self.busy else "#08765d"))

    def clear_log(self):
        self.history.clear()
        self.latest.clear()
        self.latest.setToolTip("")

    def log(self,text):
        self.history.appendPlainText(time.strftime("%H:%M:%S    ")+text)
        self.latest.setText(text.replace("\n"," "))
        self.latest.setToolTip(text)

    def copy(self):
        if not self.answer:return self.log("还没有可复制的答案。")
        QApplication.clipboard().setText(self.answer)
        self.log("已复制答案。")

    def preset(self):
        base,model=PRESETS[self.provider.currentText()]
        self.base.setText(base)
        self.model_id.setCurrentText(model)

    def new(self):
        self.saved.setCurrentRow(-1)
        self.name.clear()
        self.key.clear()
        self.provider.setCurrentIndex(0)
        self.input.setCurrentIndex(0)
        self.preset()
        self.feedback.setText("填写配置名称，保存后即可在练习台切换。")

    def edit(self,name):
        if not name or not self.store:return
        item=self.store.items[name]
        self.name.setText(name)
        self.provider.setCurrentText(item["provider"])
        self.base.setText(item["base"])
        self.key.setText(item["key"])
        self.model_id.setCurrentText(item["model"])
        self.input.setCurrentIndex(item["mode"])
        self.feedback.setText("修改名称可另存为新配置。")

    def sync(self):
        if self.store is None:
            self.feedback.setText("无法读取本地配置，原文件已保留。")
            self.model.setPlaceholderText("无法读取模型配置")
            return
        names=list(self.store.items)
        self.saved.clear()
        self.saved.addItems(names)
        self.model.clear()
        self.model.addItems(names)
        self.data=self.store.items.get(self.store.active)
        if self.data:
            self.model.setCurrentText(self.store.active)
            self.saved.setCurrentRow(names.index(self.store.active))
        else:self.new()

    def activate(self):
        if not self.store:return
        try:self.store.commit(self.store.items,self.model.currentText())
        except OSError:self.log("模型切换失败，已保留原配置。")
        self.sync()

    def fields(self):
        return dict(provider=self.provider.currentText(),base=self.base.text().strip(),
                    model=self.model_id.currentText().strip(),key=self.key.text().strip(),
                    mode=self.input.currentIndex())

    def save(self):
        if not self.store:return
        name=self.name.text().strip()
        data=self.fields()
        if not name or not data["model"] or not data["base"]:
            return self.feedback.setText("请填写配置名称、模型 ID 和接口根地址。")
        if name in self.store.items and QMessageBox.question(self,"更新配置",f"更新「{name}」及密钥？")!=QMessageBox.Yes:return
        try:self.store.save(name,data)
        except OSError:return self.feedback.setText("保存失败，请检查本地目录权限。")
        self.sync()
        self.page(0)
        self.log("已启用模型配置  "+name)

    def delete(self):
        name=self.name.text().strip()
        if not self.store or name not in self.store.items:return
        if QMessageBox.question(self,"删除配置",f"删除「{name}」及密钥？")!=QMessageBox.Yes:return
        try:self.store.remove(name)
        except OSError:return self.feedback.setText("无法更新本地配置。")
        self.sync()

    def probe(self,listing):
        data=self.fields()
        self.feedback.setText("正在请求接口…")
        def run():
            if listing:result=models(data["base"],data["key"])
            else:
                image=Image.new("RGB",(128,128),"green") if data["mode"] else None
                start=time.monotonic()
                chat(data["base"],data["model"],data["key"],"请仅回复 OK",image,timeout=30)
                result=f"模型已响应   ·   {time.monotonic()-start:.2f} 秒"
            self.send("probe",result)
        self.work(run,True)

    def refresh(self):
        if self.busy:return
        old=self.window.currentData()
        self.targets=windows()
        self.window.clear()
        titles={raw:raw.removesuffix(f"  [{hwnd}]") for raw,hwnd in self.targets.items()}
        counts=Counter(titles.values())
        for raw,title in titles.items():
            name=title if counts[title]==1 else f"{title}  ·  {self.targets[raw]}"
            self.window.addItem(name,raw)
        self.window.setCurrentIndex(self.window.findData(old) if old else -1)
        if old and old not in self.targets:
            self.serial+=1
            self.display(None)
            self.clear_answer()
            self.log("原窗口已关闭或标题已变更，请重新选择。")

    def pick(self):
        if self.preview.image:return self.enlarge()
        if not self.busy:
            self.window.showPopup()

    def clear_answer(self):
        self.question.clear()
        self.reason.clear()
        self.result.setText("—")
        self.answer=""

    def peek(self):
        hwnd=self.targets.get(self.window.currentData())
        if not hwnd or self.busy:return
        self.serial+=1
        serial=self.serial
        self.display(None)
        self.clear_answer()
        self.set_progress(0,self.count.value())
        self.mode()
        self.log("正在读取窗口画面…")
        def read():
            try:image=grab(hwnd)
            except Exception:image=None
            self.send("peek",(serial,image))
        threading.Thread(target=read,daemon=True).start()

    def display(self,image,q=None):
        pix=None
        if image:
            data=image.convert("RGB").tobytes()
            pix=QPixmap.fromImage(QImage(data,image.width,image.height,3*image.width,QImage.Format_RGB888))
        self.preview.image=pix
        self.points=q.points if q else {}
        self.paint_points()

    def paint_points(self):
        self.preview.points=getattr(self,"points",{}) if self.prefs.value("markers",True,type=bool) else {}
        self.preview.update()
        if self.zoom:
            self.large.image=self.preview.image
            self.large.points=self.preview.points
            self.large.update()

    def enlarge(self):
        if not self.preview.image:return self.log("请先选择有画面的窗口。")
        if self.zoom:return self.zoom.raise_()
        self.zoom=QDialog(self)
        self.zoom.setWindowTitle("窗口预览  ·  Esc 关闭")
        self.zoom.resize(self.screen().availableGeometry().size()*.8)
        self.zoom.setAttribute(Qt.WA_DeleteOnClose)
        self.zoom.finished.connect(lambda _:setattr(self,"zoom",None))
        self.large=Preview()
        layout(self.zoom,pad=8).addWidget(self.large)
        self.paint_points()
        self.zoom.show()

    def toggle(self):
        if self.busy:self.cancel()
        else:self.start("auto")

    def cancel(self):
        self.stop.set()
        self.set_status("停止中",True)

    def start(self,action):
        if self.busy:return
        hwnd=self.targets.get(self.window.currentData())
        if not hwnd or not u.IsWindow(hwnd):
            self.log("请先选择练习窗口。")
            self.window.showPopup()
            return
        if not self.data and action!="scan":return self.page(1)
        count=self.count.value() if action=="auto" else 1
        background=self.background.isChecked()
        profile=dict(self.data or {},allow_fill=self.fill.isChecked(),direct=self.direct.isChecked(),background=background)
        if not background:
            if u.IsIconic(hwnd):u.ShowWindow(hwnd,9)
            u.SetForegroundWindow(hwnd)
        self.clear_answer()
        self.set_progress(0,count)
        self.source.setText("正在检测")
        self.log("仅本机识别" if action=="scan" else "使用配置  "+self.model.currentText())
        def run():
            if not background and u.GetForegroundWindow()!=hwnd:
                self.send("log","请在 8 秒内切到目标窗口，获得焦点后自动开始。")
                for _ in range(80):
                    if self.stop.wait(.1):raise ValueError("已停止。")
                    if u.GetForegroundWindow()==hwnd:break
                else:raise ValueError("目标窗口未在前台，未执行操作。")
            smart.run(hwnd,profile,count,action,self.stop,self.send)
        self.work(run)

    def send(self,key,value):
        self.events.put((key,value))

    def running(self,on):
        self.busy=on
        for w in [self.window,self.model,self.refresh_btn,self.count,self.scan,self.solve,
                  self.stack.widget(1),*self.switches,*(b for b,_ in self.tabs)]:
            w.setEnabled(not on)
        self.go.setText("停止练习  F8" if on else "▶   开始练习")
        self.go.setObjectName("stop" if on else "main")
        self.go.style().unpolish(self.go)
        self.go.style().polish(self.go)

    def work(self,fn,probe=False):
        if self.busy:return
        self.stop.clear()
        self.running(True)
        self.serial+=1
        self.started=time.monotonic()
        self.time.setText("00:00")
        self.set_status("处理中")
        def worker():
            status="已完成"
            try:fn()
            except smart.Finished as exc:
                self.send("log",str(exc))
                status="已结束"
            except Exception as exc:
                if isinstance(exc,HTTPError):msg=f"HTTP {exc.code}，请检查地址、密钥或额度。"
                elif isinstance(exc,(URLError,TimeoutError)):msg="连接失败，请检查服务地址与网络。"
                elif isinstance(exc,(KeyError,TypeError,IndexError)):msg="模型输出格式不符合要求。"
                else:msg=str(exc)[:180] or "无法完成操作。"
                self.send("error" if probe else "log",msg)
                status="已停止"
            finally:self.send("done","已停止" if self.stop.is_set() else status)
        threading.Thread(target=worker,daemon=True).start()

    def poll(self):
        if self.busy:
            if u.GetAsyncKeyState(0x77)&0x8000:self.cancel()
            m,s=divmod(int(time.monotonic()-self.started),60)
            self.time.setText(f"{m:02d}:{s:02d}")
        while not self.events.empty():
            k,v=self.events.get()
            if k=="done":
                self.running(False)
                self.set_status(v,v=="已停止")
            elif k=="source":self.source.setText(v)
            elif k=="state":self.set_status(v)
            elif k=="peek":
                if not self.busy and v[0]==self.serial:
                    self.display(v[1])
                    self.log("点击画面可放大预览。" if v[1] else "暂时无法预览，请还原目标窗口。")
            elif k=="preview":self.display(*v)
            elif k=="log":self.log(v)
            elif k=="question":
                self.clear_answer()
                self.question.setPlainText(v)
            elif k=="answer":
                self.answer,reason=v
                short=len(self.answer)<=8 and "\n" not in self.answer
                self.result.setText(self.answer if short else "文字答案")
                self.reason.setPlainText(reason if short else self.answer+"\n\n"+reason)
            elif k=="progress":self.set_progress(*v)
            elif k=="error":self.feedback.setText(v)
            elif k=="probe":
                if isinstance(v,list):
                    old=self.model_id.currentText()
                    self.model_id.clear()
                    self.model_id.addItems(v)
                    if old in v:self.model_id.setCurrentText(old)
                    self.feedback.setText(f"已获取 {len(v)} 个模型，请在模型 ID 中选择。")
                else:self.feedback.setText(v)

    def closeEvent(self,event):
        self.stop.set()
        super().closeEvent(event)

def self_test(app,window):
    import native_quiz
    hwnd=int(window.winId())
    result=queue.Queue()
    def check():
        try:
            if not native_quiz.HELPER.is_file():return result.put(3)
            if not ocr(grab(hwnd)):return result.put(4)
            data=native_quiz.helper(hwnd)
            result.put(0 if isinstance(data,dict) and "nodes" in data else 5)
        except Exception as exc:
            if sys.stderr:print(exc,file=sys.stderr)
            result.put(6)
    def finish():
        if result.empty():return QTimer.singleShot(100,finish)
        window.page(1)
        app.exit(result.get() if window.key.isVisible() else 7)
    QTimer.singleShot(600,lambda:threading.Thread(target=check,daemon=True).start())
    QTimer.singleShot(700,finish)
    QTimer.singleShot(30000,lambda:app.exit(8))

if __name__=="__main__":
    app=QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window=Studio()
    window.show()
    if "--self-test" in sys.argv:self_test(app,window)
    sys.exit(app.exec())
