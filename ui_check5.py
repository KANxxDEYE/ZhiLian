"""Exercise the glass UI with synthetic profiles and windows."""
import os
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from studio5 import Studio,QApplication,STYLE,Profiles,Image

app=QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(STYLE)
with tempfile.TemporaryDirectory() as temp:
    db=Profiles(Path(temp)/"models.dat")
    with patch("studio5.Profiles",return_value=db),patch("studio5.windows",return_value={"模拟练习窗口":100}):
        w=Studio()
    w.resize(1230,760)
    w.show()
    def shot(name):
        app.processEvents()
        app.processEvents()
        assert w.grab().save(name+".png")
    shot("ui50")
    w.model.showPopup()
    assert w.stack.currentIndex()==1
    w.key.setText("temporary-fixture")
    w.base.setText("http://127.0.0.1:11434/v1/")
    assert not w.key.text()
    with patch("studio5.models",return_value=["model-a","model-b"]):
        w.probe(True)
        until=time.monotonic()+3
        while w.busy and time.monotonic()<until:
            time.sleep(.01)
            w.poll()
        assert w.model_id.count()==2 and not w.busy
    w.name.setText("本地练习")
    w.save()
    assert w.model.currentText()=="本地练习"
    w.page(1)
    w.resize(940,610)
    shot("model50")
    w.page(0)
    w.window.setCurrentIndex(0)
    w.count.setValue(10)
    w.background.click()
    def simulate(hwnd,profile,count,action,stop,send):
        assert action=="auto" and profile["background"] and count==10
        send("preview",(Image.new("RGB",(500,360),"white"),None))
        send("question","光在真空中的传播速度约为？\nA. 340 m/s\nB. 3 × 10⁶ m/s\nC. 3 × 10⁸ m/s\nD. 3 × 10⁵ m/s")
        send("answer",("C","光在真空中的速度约为每秒 30 万千米，换算成米每秒即为 3 × 10⁸ m/s。"))
        send("progress",(4,10))
        stop.wait(1)
    with patch("studio5.u.IsWindow",return_value=True),patch("studio5.smart.run",simulate):
        w.go.click()
        time.sleep(.22)
        w.poll()
        shot("compact50")
        assert w.answer=="C" and w.bar.value()==4 and w.busy
        w.go.click()
        time.sleep(.1)
        w.poll()
        assert not w.busy and w.stop.is_set()
    w.enlarge()
    assert w.large.isVisible()
    w.zoom.close()
    w.send("question","多行题干"*100)
    w.send("answer",("文字答案测试"*30,"解析"))
    w.poll()
    assert w.reason.toPlainText().startswith(w.answer)
    w.page(2)
    w.page(3)
    w.close()
    print("PASS")
