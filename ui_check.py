"""Render the application's own windows with synthetic data, never personal profiles."""
import queue,threading,time
from types import SimpleNamespace
from unittest.mock import patch
from studio import Studio,grab,u,Image

def check():
    with patch("studio.Profiles",return_value=SimpleNamespace(items={},active="")),patch("studio.windows",return_value={}):
        app=Studio()
    def shot(name):
        app.update()
        hwnd=u.GetAncestor(app.winfo_id(),2)
        images=queue.Queue()
        def worker():
            try:images.put(grab(hwnd))
            except Exception as e:images.put(e)
        app.after(450,lambda:threading.Thread(target=worker,daemon=True).start())
        end=time.monotonic()+8
        while images.empty() and time.monotonic()<end:
            app.update()
            time.sleep(.02)
        image=images.get_nowait()
        if not isinstance(image,Image.Image):raise image
        image.save(name+".png")
    try:
        app.geometry("1240x796")
        app.update()
        shot("ui36")
        app.geometry("1000x650")
        app.switches[1].invoke()
        assert app.background.get()
        app.target.set("卡片模拟 · 本地练习")
        app.active.set("练习模型")
        app.count.set("10")
        app.notice.config(text="仅发送题目文字")
        import sys
        if len(sys.argv)>1:
            app.preview=(Image.open(sys.argv[1]).convert("RGB"),None)
        app.draw()
        app.running_controls(True)
        app.elapsed.config(text="00:18")
        app.emit('progress',(2,10))
        app.emit('state','选择并核对')
        app.emit('question','【单选题】 2. MAXScript 的核心作用是（ ）\nA. 管理材质贴图\nB. 控制渲染输出\nC. 编辑模型顶点\nD. 编写脚本实现自动化操作')
        app.emit('answer',('D','可通过脚本自动执行重复操作。'))
        app.log("已读取 10 道题，正在核对选项。")
        app.log("第 2 题 · 单选题已完成")
        shot("compact36")
        assert abs(app.bar.winfo_width()/app.bar.master.winfo_width()-.2)<.01
        assert app.answer_text=="D" and app.start_btn.winfo_ismapped() and app.hint.winfo_ismapped()
        app.running_controls(False)
        app.emit('done','已完成')
        app.page(1)
        shot("model36")
        assert app.key.winfo_ismapped()
        app.page(0)
        app.preview=(Image.new("RGB",(300,200),"white"),None)
        app.enlarge()
        app.update()
        assert app.large.winfo_ismapped()
        app.zoom.destroy()
        print("PASS")
    finally:app.destroy()

if __name__=="__main__":check()
