"""Visual components for the Windows practice studio."""
from math import sin, pi
from PySide6.QtCore import Qt, QRectF, QPointF, QVariantAnimation, QEasingCurve, Signal, QEvent, QTimer, QPoint, QSize
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QLineEdit, QStyledItemDelegate, QAbstractItemView
from PySide6.QtGui import (QColor, QPainter, QPen, QLinearGradient, QRadialGradient,
                           QFont, QPixmap, QIcon, QPainterPath, QPolygonF)
from PySide6.QtWidgets import (QWidget, QLabel, QPushButton, QComboBox, QVBoxLayout,
                               QHBoxLayout, QSpinBox, QStyle, QStyleOptionSpinBox, QSizePolicy, QPlainTextEdit, QGraphicsDropShadowEffect)

BLUE="#0966ed"
MUTED="#566782"
INK="#132038"
CENTER=Qt.AlignCenter
STYLE="""
QWidget { font: 14px "Microsoft YaHei UI"; color:#132038; }
QLabel, QPlainTextEdit {background:transparent; border:none;}
QToolTip {background:white;color:#132038;padding:5px;}
QPushButton,QSpinBox,QComboBox,QLineEdit,QListWidget {
 background:rgba(255,255,255,155); border:1px solid rgba(255,255,255,235);
 border-radius:12px; padding:7px 12px; selection-background-color:#2979f9;}
QPushButton {font-weight:600; padding:8px 16px; border-radius:15px;}
QPushButton:hover,QComboBox:hover {background:rgba(255,255,255,225);}
QPushButton:focus,QLineEdit:focus,QComboBox:focus,QSpinBox:focus {border:1px solid #65a7ff;}
QPushButton:pressed {background:#cfdef8;}
QPushButton:disabled,QComboBox:disabled {color:#8393aa;}
QPushButton#main {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #50a9ff,stop:0.45 #147aff,stop:1 #0754e8);color:white;border:1px solid #77baff;border-radius:16px;font-size:15px;padding:9px 21px;}
QPushButton#main:hover {background:#187fff;}
QPushButton#main:pressed {background:#024eca;}
QPushButton#stop {color:white;background:#cf3547;border-radius:16px;}
QPushButton#flat {background:transparent;color:#255ca4;border:none;padding:5px 8px;border-radius:10px;}
QPushButton#flat:hover {background:rgba(255,255,255,185);}
QPushButton#nav {text-align:left; background:transparent;border:1px solid transparent;font-size:16px;font-weight:500;padding:10px 13px;border-radius:21px;}
QPushButton#nav:hover {background:rgba(255,255,255,95);}
QPushButton#nav:checked {background:transparent;color:#005ee7;font-weight:700;}
QSpinBox::up-button,QSpinBox::down-button {width:22px;height:15px;border:none;background:transparent;}
QComboBox::drop-down {border:none;width:25px;}
QComboBox QAbstractItemView {background:white;selection-background-color:#d4e7ff;selection-color:#113b7a;outline:none;}
QComboBox#picker {background:transparent;border:none;padding-left:3px;font-size:15px;font-weight:600;}
QComboBox#picker:hover {background:rgba(255,255,255,115);}
QListWidget::item {padding:10px;border-radius:9px;}
QListWidget::item:selected {background:#d5e8ff;color:#005cde;}
QProgressBar {background:#d4e0f3;border:none;border-radius:4px;}
QProgressBar::chunk {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #51acff,stop:1 #075cfd);border-radius:4px;}
QScrollBar:vertical {background:transparent;border:none;width:7px;}
QScrollBar::handle:vertical {background:#bacce5;min-height:24px;border-radius:3px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
"""

def layout(parent=None, horizontal=False, pad=0, gap=10):
    box=(QHBoxLayout if horizontal else QVBoxLayout)(parent)
    box.setContentsMargins(pad,pad,pad,pad)
    box.setSpacing(gap)
    return box

def row(box,gap=10):
    r=layout(horizontal=True,gap=gap)
    box.addLayout(r)
    return r

def label(text="",size=14,color=INK,weight=400):
    w=QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setStyleSheet(f"font-size:{size}px;color:{color};font-weight:{weight};")
    return w

def button(text,fn,kind=""):
    b=QPushButton(text)
    b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(fn)
    return b

def output(size=15):
    t=QPlainTextEdit()
    t.setReadOnly(True)
    t.setMinimumSize(0,0)
    t.setStyleSheet(f"font-size:{size}px;")
    return t

def paint(device):
    p=QPainter(device)
    p.setRenderHint(QPainter.Antialiasing)
    return p

def icon(symbol,color=INK):
    pm=QPixmap(56,56)
    pm.fill(Qt.transparent)
    p=paint(pm)
    f=QFont("Segoe MDL2 Assets")
    f.setPixelSize(42)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(pm.rect(),CENTER,symbol)
    p.end()
    return QIcon(pm)

def logo():
    pm=QPixmap(128,128)
    pm.fill(Qt.transparent)
    p=paint(pm)
    g=QLinearGradient(15,0,100,126)
    for t,c in [(0,"#74e0ff"),(.4,"#168aff"),(.85,"#064bfa"),(1,"#4185ff")]:
        g.setColorAt(t,QColor(c))
    p.setBrush(g)
    p.setPen(QPen(QColor("#c3eaff"),3))
    p.drawRoundedRect(QRectF(2,2,124,124),33,33)
    p.setPen(Qt.NoPen)
    p.setBrush(Qt.white)
    for y in (78,60):
        p.drawPolygon(QPolygonF([QPointF(x,y+dy) for x,dy in [(26,0),(64,20),(102,0),(102,12),(64,32),(26,12)]]))
    p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in [(25,43),(64,22),(103,43),(64,64)]]))
    p.end()
    return pm

class Backdrop(QWidget):
    def paintEvent(self,event):
        p=paint(self)
        w,h=self.width(),self.height()
        p.fillRect(self.rect(),QColor("#eaf2fc"))
        for x,y,r,color in [(0,.15,.53,"#9fc7fb"),(.53,0,.4,"#ffffff"),(.96,.42,.45,"#a8dcee"),(.32,1,.49,"#b5c8f8"),(.97,1,.38,"#f9fbff")]:
            g=QRadialGradient(x*w,y*h,r*w)
            g.setColorAt(0,QColor(color))
            clear=QColor(color)
            clear.setAlpha(0)
            g.setColorAt(1,clear)
            p.fillRect(self.rect(),g)
        p.end()

class Glass(QWidget):
    def __init__(self,opacity=170,radius=23):
        super().__init__()
        self.opacity=opacity
        self.radius=radius
        shadow=QGraphicsDropShadowEffect(self)
        shadow.setOffset(0,5)
        shadow.setBlurRadius(18)
        shadow.setColor(QColor(27,65,131,33))
        self.setGraphicsEffect(shadow)

    def paintEvent(self,event):
        p=paint(self)
        rect=QRectF(self.rect()).adjusted(1,1,-1,-1)
        g=QLinearGradient(rect.topLeft(),rect.bottomRight())
        for t,a in [(0,55),(.34,0),(.79,-18),(1,35)]:
            g.setColorAt(t,QColor(255,255,255,min(255,self.opacity+a)))
        p.setBrush(g)
        p.setPen(QPen(QColor(255,255,255,225),1.6))
        p.drawRoundedRect(rect,self.radius,self.radius)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255,255,255,75),3))
        p.drawRoundedRect(rect.adjusted(2,2,-2,-2),self.radius-2,self.radius-2)
        p.end()

class NavigationRail(Glass):
    """Paint one shared selection behind the three adjacent tabs."""
    highlight=Signal(int)
    dropped=Signal(int)

    def __init__(self):
        super().__init__(89,31)
        self.buttons=[]
        self.selected=0
        self.position=self.stretch=self.fade=0.0
        self.motion=QVariantAnimation(self)
        self.motion.setStartValue(0.0)
        self.motion.setEndValue(1.0)
        self.motion.valueChanged.connect(self.advance)
        self.spring=QEasingCurve(QEasingCurve.OutBack)
        self.spring.setOvershoot(1.12)
        self.held=None
        self.dragging=False
        self.hold=QTimer(self)
        self.hold.setSingleShot(True)
        self.hold.setInterval(300)
        self.hold.timeout.connect(self.begin_drag)

    def attach(self,buttons):
        self.buttons=buttons
        for button in buttons[:3]:
            button.installEventFilter(self)

    def eventFilter(self,button,event):
        kind=event.type()
        if kind in (QEvent.MouseButtonPress,QEvent.MouseButtonDblClick) and event.button()==Qt.LeftButton and button.isEnabled():
            self.held=button
            self.pointer=event.position()
            self.offset=self.pointer.y()
            self.hold.start()
        elif self.held is button:
            if kind==QEvent.MouseMove:
                self.pointer=event.position()
                if self.dragging:
                    self.follow()
                    return True
            elif kind==QEvent.MouseButtonRelease and event.button()==Qt.LeftButton:
                if self.dragging:
                    self.pointer=event.position()
                    self.follow()
                    self.finish_drag(True)
                    return True
                self.hold.stop()
                self.held=None
            elif kind in (QEvent.WindowDeactivate,QEvent.Hide,QEvent.UngrabMouse,QEvent.EnabledChange):
                self.finish_drag(False)
            elif kind==QEvent.KeyPress and event.key()==Qt.Key_Escape:
                self.finish_drag(False)
                return True
        return False

    def begin_drag(self):
        if self.held is None:return
        self.motion.stop()
        self.dragging=True
        self.held.setCursor(Qt.ClosedHandCursor)
        self.candidate=None
        self.follow()

    def follow(self):
        step=max(1,self.buttons[1].y()-self.buttons[0].y())
        raw=self.buttons.index(self.held)+(self.pointer.y()-self.offset)/step
        clamped=max(0,min(2,raw))
        # Rubber-band at the ends, without crossing into the settings controls.
        excess=raw-clamped
        self.position=clamped+.16*excess/(1+abs(excess))
        self.stretch=2+5*abs(sin(pi*clamped))
        self.fade=0.
        index=int(clamped+.5)
        if index!=self.candidate:
            self.candidate=index
            self.highlight.emit(index)
        self.update()

    def finish_drag(self,commit):
        self.hold.stop()
        button,self.held=self.held,None
        if button is None:return
        button.setDown(False)
        if not self.dragging:return
        self.dragging=False
        button.setCursor(Qt.PointingHandCursor)
        inside=-24<=self.pointer.x()<=button.width()+24
        if commit and inside:
            self.dropped.emit(self.candidate)
        else:
            self.highlight.emit(self.selected)
            self.select(self.selected)

    def select(self,index):
        if self.selected==index and (self.motion.state()==QVariantAnimation.Running or
                                    (not self.stretch and (index==3 or self.position==index))):return
        self.motion.stop()
        self.selected=index
        # Preferences is below the controls. Crossfade instead of sliding over them.
        if index!=3 and self.fade==1.0:self.position=float(index)
        self.origin=self.position,self.stretch,self.fade
        self.distance=0 if index==3 else index-self.position
        self.motion.setDuration(220 if index==3 or self.fade else 350)
        self.motion.start()

    def advance(self,t):
        start,stretch,fade=self.origin
        remaining=(1-t)**3
        self.position=start+self.distance*self.spring.valueForProgress(t)
        self.stretch=stretch*remaining+min(1,abs(self.distance))*sin(pi*t)**2*(1-t)**2*23
        self.fade=fade*remaining+(1-remaining)*float(self.selected==3)
        self.update()

    def paintEvent(self,event):
        super().paintEvent(event)
        if len(self.buttons)!=4:return
        p=paint(self)
        first,second,_,prefs=self.buttons
        rect=QRectF(first.geometry())
        rect.translate(0,self.position*(second.y()-first.y()))
        s=self.stretch
        rect.adjust(s*.35,-s,-s*.35,s)
        for bounds,opacity in [(rect,1-self.fade),(QRectF(prefs.geometry()),self.fade)]:
            if opacity<=0:continue
            p.setOpacity(opacity)
            area=bounds.adjusted(1,1,-1,-1)
            radius=area.height()/2
            gradient=QLinearGradient(area.topLeft(),area.bottomLeft())
            for stop,color in [(0,"#f9fcff"),(.17,"#deeefe"),(.68,"#bedaff"),(1,"#f8ffff")]:
                gradient.setColorAt(stop,QColor(color))
            p.setBrush(QColor(45,103,193,24))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(area.translated(0,3),radius,radius)
            p.setBrush(gradient)
            p.setPen(QPen(Qt.white,1.3))
            p.drawRoundedRect(area,radius,radius)
        p.end()


class Switch(QPushButton):
    def __init__(self,title,checked):
        super().__init__()
        self.setAccessibleName(title)
        self.setFixedSize(47,28)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(True)
        self.setChecked(checked)
        self.posx=float(checked)
        self.motion=QVariantAnimation(self)
        self.motion.setDuration(205)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self.slide)
        self.toggled.connect(self.move_knob)

    def move_knob(self,on):
        self.motion.stop()
        self.motion.setStartValue(self.posx)
        self.motion.setEndValue(float(on))
        self.motion.start()

    def slide(self,x):
        self.posx=x
        self.update()

    def paintEvent(self,event):
        p=paint(self)
        if not self.isEnabled():p.setOpacity(.55)
        g=QLinearGradient(0,1,0,27)
        for t,c in enumerate(("#279cff","#034cff") if self.isChecked() else ("#a8b7cf","#c2cde0")):
            g.setColorAt(t,QColor(c))
        p.setPen(QPen(QColor(BLUE if self.hasFocus() else "#ffffff"),1))
        p.setBrush(g)
        p.drawRoundedRect(QRectF(1,1,45,26),13,13)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(18,46,110,65))
        p.drawEllipse(QRectF(4+19*self.posx,5,22,22))
        p.setBrush(Qt.white)
        p.drawEllipse(QRectF(4+19*self.posx,3.5,21,21))
        p.end()

class Stepper(QSpinBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=paint(self)
        p.setPen(QPen(QColor(MUTED),1.5))
        for kind,sign in [(QStyle.SC_SpinBoxUp,-1),(QStyle.SC_SpinBoxDown,1)]:
            opt=QStyleOptionSpinBox()
            self.initStyleOption(opt)
            c=self.style().subControlRect(QStyle.CC_SpinBox,opt,kind,self).center()
            p.drawPolyline(QPolygonF([QPointF(c.x()+x,c.y()+y*sign) for x,y in [(-4,-1),(0,2),(4,-1)]]))
        p.end()

class ChoiceRow(QStyledItemDelegate):
    def __init__(self,view,owner):
        super().__init__(view)
        self.owner=owner
        self.window_icon=icon("\ue737",MUTED)
        self.tick=icon("\ue73e",BLUE)

    def paint(self,p,opt,index):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        rect=opt.rect.adjusted(1,2,-1,-2)
        active=index.data(Qt.UserRole)==self.owner.currentIndex()
        hover=opt.state & QStyle.State_MouseOver
        focus=opt.state & QStyle.State_Selected
        if active or hover or focus:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#d5e7ff" if active else "#e2edff" if hover else "#eaf2ff"))
            p.drawRoundedRect(QRectF(rect),12,12)
        area=rect.adjusted(13,0,-38,0)
        if self.owner.windows:
            self.window_icon.paint(p,area.x(),area.center().y()-11,22,22)
            area.adjust(32,0,0,0)
        font=opt.font
        font.setBold(active)
        p.setFont(font)
        p.setPen(QColor(BLUE if active else INK))
        p.drawText(area,Qt.AlignVCenter|Qt.AlignLeft,
                   p.fontMetrics().elidedText(index.data(),Qt.ElideMiddle,area.width()))
        if active:self.tick.paint(p,rect.right()-31,rect.center().y()-11,22,22)
        p.restore()


class ChoicePopup(QWidget):
    def __init__(self,owner):
        super().__init__(owner,Qt.Popup|Qt.FramelessWindowHint|Qt.NoDropShadowWindowHint)
        self.owner=owner
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoMouseReplay)
        box=layout(self,pad=18,gap=7)
        self.search=QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("搜索窗口名称或编号" if owner.windows else "搜索模型")
        self.search.addAction(icon("\ue721",MUTED),QLineEdit.LeadingPosition)
        self.search.setStyleSheet("QLineEdit{background:#ffffff;border:1px solid #d8e5fa;padding:7px;border-radius:13px;} QLineEdit:focus{border-color:#80b7ff;}")
        self.search.textChanged.connect(self.filter_rows)
        box.addWidget(self.search)
        self.items=QListWidget()
        self.items.setItemDelegate(ChoiceRow(self.items,owner))
        self.items.setStyleSheet("QListWidget{background:transparent;border:none;padding:0;outline:none;}")
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.items.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.items.setMouseTracking(True)
        self.items.setCursor(Qt.PointingHandCursor)
        self.items.itemClicked.connect(self.accept_item)
        box.addWidget(self.items,1)
        self.none=label("没有找到匹配项",14,MUTED)
        self.none.setAlignment(CENTER)
        box.addWidget(self.none,1)
        for child in [self.search,self.items]:child.installEventFilter(self)
        self.animation=QVariantAnimation(self)
        self.animation.setDuration(165)
        self.animation.setEasingCurve(QEasingCurve.OutCubic)
        self.animation.setStartValue(0.)
        self.animation.setEndValue(1.)
        self.animation.valueChanged.connect(self.animate)

    def paintEvent(self,event):
        p=paint(self)
        r=QRectF(self.rect()).adjusted(8,8,-8,-8)
        p.setPen(Qt.NoPen)
        for i in range(6,0,-1):
            p.setBrush(QColor(34,67,122,7))
            p.drawRoundedRect(r.adjusted(-i,2-i,i,i+2),20+i,20+i)
        g=QLinearGradient(r.topLeft(),r.bottomRight())
        g.setColorAt(0,QColor(249,252,255,253))
        g.setColorAt(1,QColor(230,241,255,251))
        p.setPen(QPen(Qt.white,1.5))
        p.setBrush(g)
        p.drawRoundedRect(r,20,20)
        p.end()

    def animate(self,t):
        self.setWindowOpacity(.45+.55*t)
        self.move(self.anchor+QPoint(0,round(self.shift*(1-t))))

    def open_list(self):
        owner=self.owner
        self.items.clear()
        for i in range(owner.count()):
            item=QListWidgetItem(owner.itemText(i),self.items)
            item.setData(Qt.UserRole,i)
            item.setToolTip(owner.itemData(i) if owner.windows else owner.itemText(i))
            item.setSizeHint(QSize(0,43))
        searchable=owner.windows or owner.count()>7
        self.search.setVisible(searchable)
        self.search.clear()
        self.filter_rows("")
        room=owner.screen().availableGeometry()
        top=owner.mapToGlobal(QPoint(0,0))
        bottom=top.y()+owner.height()
        width=min(room.width(),max(345 if owner.windows else 270,owner.width()+16))
        height=36+min(7,owner.count())*43+(self.search.sizeHint().height()+7 if searchable else 0)
        below=room.bottom()-bottom
        above=top.y()-room.top()
        up=below<height and above>below
        height=min(height,above if up else below)
        self.resize(width,height)
        self.shift=7 if up else -7
        self.anchor=QPoint(max(room.left(),min(top.x()-8,room.right()-width+1)),top.y()-height if up else bottom)
        self.animation.stop()
        self.animate(0.)
        self.show()
        (self.search if searchable else self.items).setFocus()
        if self.items.currentItem():self.items.scrollToItem(self.items.currentItem())
        self.animation.start()

    def filter_rows(self,text):
        query=text.strip().casefold()
        self.matches=[]
        for i in range(self.items.count()):
            item=self.items.item(i)
            match=query in item.toolTip().casefold()
            item.setHidden(not match)
            if match:self.matches.append(i)
        self.none.setVisible(not self.matches)
        self.items.setVisible(bool(self.matches))
        active=self.owner.currentIndex()
        self.items.setCurrentRow(active if active in self.matches else next(iter(self.matches),-1))
        if not query:self.items.clearSelection()

    def eventFilter(self,child,event):
        if event.type()==QEvent.KeyPress:
            key=event.key()
            if key==Qt.Key_Escape:
                self.hide()
                return True
            if key in (Qt.Key_Enter,Qt.Key_Return):
                self.accept_item(self.items.currentItem())
                return True
            if key in (Qt.Key_Up,Qt.Key_Down) and self.matches:
                current=self.items.currentRow()
                i=self.matches.index(current) if current in self.matches else -1
                i=max(0,min(len(self.matches)-1,i+(1 if key==Qt.Key_Down else -1)))
                self.items.setCurrentRow(self.matches[i])
                return True
        return False

    def accept_item(self,item):
        if not item or item.isHidden():return
        i=item.data(Qt.UserRole)
        self.hide()
        self.owner.setCurrentIndex(i)
        self.owner.activated.emit(i)

    def hideEvent(self,event):
        self.animation.stop()
        QComboBox.hidePopup(self.owner)
        super().hideEvent(event)


class Selector(QComboBox):
    empty=Signal()
    opening=Signal()
    windows=False
    popup=None
    def showPopup(self):
        self.opening.emit()
        if not self.count() and not self.isEditable():return self.empty.emit()
        if not self.count():return
        if self.popup is None:self.popup=ChoicePopup(self)
        self.popup.open_list()

    def hidePopup(self):
        if self.popup and self.popup.isVisible():self.popup.hide()
        else:super().hidePopup()

    def paintEvent(self,event):
        super().paintEvent(event)
        p=paint(self)
        p.setPen(QPen(QColor(MUTED),1.5))
        x,y=self.width()-14,self.height()/2
        p.drawPolyline(QPolygonF([QPointF(x-5,y-2),QPointF(x,y+3),QPointF(x+5,y-2)]))
        p.end()

class Picker(Selector):
    def __init__(self,placeholder):
        super().__init__()
        self.setObjectName("picker")
        self.setPlaceholderText(placeholder)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(37)
        self.currentTextChanged.connect(self.setToolTip)

class Preview(QWidget):
    clicked=Signal()
    def __init__(self):
        super().__init__()
        self.image=None
        self.points={}
        self.setMinimumSize(100,100)
        self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self,e):
        if e.button()==Qt.LeftButton:self.clicked.emit()

    def paintEvent(self,event):
        p=paint(self)
        w,h=self.width(),self.height()
        path=QPainterPath()
        path.addRoundedRect(QRectF(self.rect()),16,16)
        p.setClipPath(path)
        p.fillRect(self.rect(),QColor(220,235,252,130))
        if self.image:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            scale=min(w/self.image.width(),h/self.image.height())
            a,b=self.image.width()*scale,self.image.height()*scale
            x,y=(w-a)/2,(h-b)/2
            p.drawPixmap(QRectF(x,y,a,b),self.image,QRectF(self.image.rect()))
            for name,(px,py) in self.points.items():
                text="→" if name=="下一题" else name
                width=max(24,p.fontMetrics().horizontalAdvance(text)+12)
                rect=QRectF(x+px*scale-width/2,y+py*scale-12,width,24)
                p.setPen(QPen(Qt.white,1))
                p.setBrush(QColor(BLUE))
                p.drawRoundedRect(rect,12,12)
                p.drawText(rect,CENTER,text)
        else:
            p.translate(w/2,h/2-36)
            for x in range(-126,127,18):
                for y in range(-72,73,18):
                    p.setPen(QPen(QColor(98,151,231,68),2,Qt.SolidLine,Qt.RoundCap))
                    p.drawPoint(x,y)
            for angle,color in [(-14,"#a2caff"),(10,"#69a8ff"),(0,"#ffffff")]:
                p.save()
                p.rotate(angle)
                p.setPen(QPen(Qt.white,1.5))
                p.setBrush(QColor(color))
                p.drawRoundedRect(QRectF(-46,-36,92,72),12,12)
                p.restore()
            p.setPen(QPen(QColor("#428aff"),4,Qt.SolidLine,Qt.RoundCap))
            for i,length in enumerate([42,30,36]):
                p.drawLine(-25,i*13-15,-25+length,i*13-15)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(BLUE))
            p.drawEllipse(QPointF(37,26),17,17)
            p.setPen(QPen(Qt.white,3,Qt.SolidLine,Qt.RoundCap))
            p.drawLine(30,26,44,26)
            p.drawLine(37,19,37,33)
            for dy,size,text,color in [(81,18,"选择练习窗口",INK),(111,13,"点击这里选择浏览器或桌面应用",MUTED)]:
                font=QFont("Microsoft YaHei UI")
                font.setPixelSize(size)
                font.setBold(size>16)
                p.setFont(font)
                p.setPen(QColor(color))
                p.drawText(QRectF(-w/2,dy-14,w,28),CENTER,text)
        p.end()
