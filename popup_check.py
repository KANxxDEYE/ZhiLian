from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from studio5 import QApplication,Studio,STYLE
app=QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(STYLE)
targets={f"{title}  [{n}]":n for n,title in enumerate(["物理练习 · Microsoft Edge","知练文档","设置","设置","文件资源管理器","数学练习 · Chrome","课程笔记","练习报告"],100)}
with patch("studio5.windows",return_value=targets),patch("studio5.Profiles",return_value=SimpleNamespace(items={},active="")),patch("studio5.grab",return_value=None) as grab:
    w=Studio()
    w.resize(1100,710)
    w.show()
    QTest.qWait(180)
    c=w.window
    c.setCurrentIndex(0)
    def open_picker(c):
        QTest.mouseClick(c,Qt.LeftButton,pos=QPoint(c.width()-12,c.height()//2))
        QTest.qWait(220)
        assert c.popup and c.popup.isVisible()
        return c.popup
    p=open_picker(c)
    assert c.currentText()=="物理练习 · Microsoft Edge"
    assert c.itemText(2)!=c.itemText(3)
    p.grab().save("picker53.png")
    p.search.setText("设置")
    assert p.matches==[2,3]
    QTest.keyClick(p.search,Qt.Key_Down)
    QTest.keyClick(p.search,Qt.Key_Return)
    QTest.qWait(100)
    assert not p.isVisible() and targets[c.currentData()]==103
    grab.assert_called_with(103)
    open_picker(c)
    p.search.setText("no-match")
    assert p.none.isVisible()
    QTest.keyClick(p.search,Qt.Key_Escape)
    assert not p.isVisible() and targets[c.currentData()]==103
    open_picker(c)
    p.search.setText("105")
    assert p.matches==[5]
    QTest.mouseClick(p.items.viewport(),Qt.LeftButton,pos=p.items.visualItemRect(p.items.item(5)).center())
    assert targets[c.currentData()]==105
    w.page(1)
    QTest.qWait(100)
    q=open_picker(w.provider)
    QTest.keyClick(q.items,Qt.Key_Down)
    QTest.keyClick(q.items,Qt.Key_Return)
    assert w.provider.currentIndex()==1
    w.close()
    print("PASS")
