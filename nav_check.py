"""Sample the actual sidebar animation without opening any user profiles."""
from types import SimpleNamespace
from unittest.mock import patch
from studio5 import QApplication,Studio,STYLE,Image,QImage
from PySide6.QtCore import QRect, QPoint, Qt
from PySide6.QtTest import QTest

app=QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(STYLE)
with patch("studio5.windows",return_value={}),patch("studio5.Profiles",return_value=SimpleNamespace(items={},active="")):
    w=Studio()
w.show()
app.processEvents()
rail=w.rail
motion=rail.motion
frames=[]
delays=[]
def sample(delay):
    rect=QRect(0,rail.buttons[0].y()-10,rail.width(),rail.buttons[2].geometry().bottom()-rail.buttons[0].y()+22)
    im=w.grab(rect.translated(rail.pos())).toImage().convertToFormat(QImage.Format_RGBA8888)
    frames.append(Image.frombytes("RGBA",(im.width(),im.height()),bytes(im.bits())).convert("RGB"))
    delays.append(delay)

sample(600)
for i in [1,2,0]:
    rail.buttons[i].click()
    motion.pause()
    for t in range(0,351,25):
        motion.setCurrentTime(t)
        sample((20 if t%50==0 else 30) if t!=350 else 530)
    assert abs(rail.position-i)<.001 and w.stack.currentIndex()==i
frames[0].save("sidebar51.gif",save_all=True,append_images=frames[1:],duration=delays,loop=0)
frames[0].save("nav-start.png")
frames[4].save("nav-moving.png")
for i in [2,1,2,0,3,1,0,2]:
    old=rail.position
    rail.buttons[i].click()
    assert abs(rail.position-old)<.001
    QTest.qWait(45)
QTest.qWait(430)
assert rail.position==2 and rail.fade==0
rail.buttons[2].click()
assert rail.buttons[2].isChecked()
w.page(3)
w.resize(940,610)
QTest.qWait(300)
assert rail.fade==1
w.page(0)
QTest.qWait(300)
assert rail.position==0 and rail.fade==0
frames.clear()
delays.clear()
sample(450)
first,second,third,_=rail.buttons
origin=first.rect().center()
step=second.y()-first.y()
def hold(button):
    QTest.mousePress(button,Qt.LeftButton,pos=origin)
    QTest.qWait(355)
    assert rail.dragging

hold(first)
sample(140)
for dy in list(range(0,130,5))+list(range(125,37,-5))+list(range(40,94,5)):
    pt=origin+QPoint(0,dy)
    QTest.mouseMove(first,pt)
    assert w.stack.currentIndex()==0
    assert 0<=rail.position<2.17
    sample(30)
assert rail.candidate==2 and 1.5<rail.position<2
QTest.mouseRelease(first,Qt.LeftButton,pos=pt)
assert w.stack.currentIndex()==2 and not rail.dragging
motion.pause()
for t in range(0,351,25):
    motion.setCurrentTime(t)
    sample(30 if t!=350 else 650)
assert rail.position==2 and rail.stretch<.01
frames[0].save("sidebar52.gif",save_all=True,append_images=frames[1:],duration=delays,loop=0)
hold(third)
QTest.mouseMove(third,origin-QPoint(0,step))
assert rail.candidate==1
QTest.keyClick(third,Qt.Key_Escape)
QTest.mouseRelease(third,Qt.LeftButton,pos=origin)
QTest.qWait(400)
assert not rail.dragging and rail.position==2 and third.isChecked()
hold(third)
QTest.mouseRelease(third,Qt.LeftButton,pos=origin+QPoint(200,-step))
QTest.qWait(400)
assert w.stack.currentIndex()==2 and rail.position==2
hold(third)
QTest.mouseRelease(third,Qt.LeftButton,pos=origin-QPoint(0,2*step))
QTest.qWait(400)
assert w.stack.currentIndex()==0 and rail.position==0
QTest.mouseClick(second,Qt.LeftButton)
assert w.stack.currentIndex()==1
hold(second)
QTest.mouseRelease(second,Qt.LeftButton,pos=origin)
QTest.qWait(400)
assert rail.position==1 and rail.stretch<.01 and second.isChecked()
w.close()
print("PASS")
