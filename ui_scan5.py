"""Scan only our bundled local demo with the actual Studio window."""
import subprocess,uuid
import sys
import time
import tempfile
from pathlib import Path
from unittest.mock import patch
from studio5 import Studio,QApplication,STYLE,Profiles,windows,u

def wait_for(fn,limit=12):
    end=time.monotonic()+limit
    while time.monotonic()<end:
        app.processEvents()
        if fn():return
        time.sleep(.03)
    raise TimeoutError("local practice timed out")

app=QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(STYLE)
title_id="本地练习题-"+uuid.uuid4().hex[:6]
demo_code="import demo;demo.root.title("+repr(title_id)+");demo.root.after(45000,demo.root.destroy);demo.root.mainloop()"
with tempfile.TemporaryDirectory() as tmp,subprocess.Popen([sys.executable,"-c",demo_code]) as demo:
    try:
        def practice():
            return {title:hwnd for title,hwnd in windows().items() if title.startswith(title_id)}
        wait_for(practice)
        with patch("studio5.Profiles",return_value=Profiles(Path(tmp)/"models.dat")),patch("studio5.windows",side_effect=practice):
            w=Studio()
            w.resize(1230,760)
            w.show()
            app.processEvents()
            w.window.setCurrentIndex(0)
            w.peek()
            wait_for(lambda:w.preview.image is not None)
            w.scan.click()
            wait_for(lambda:not w.busy,25)
            print(w.history.toPlainText())
            assert w.question.toPlainText() and w.bar.value()>0
            w.grab().save("scan50.png")
            w.close()
            print("PASS")
    finally:
        for hwnd in practice().values():u.PostMessageW(hwnd,0x10,0,0)
