"""Only exercise the local progress-card fixture. No model service required."""
from browser_stress import browsers,windows,u,nq,smart,Path,threading,secrets,time,patch,subprocess

def check(browser):
    token=secrets.token_hex(8)
    def find():
        return next((h for t,h in windows().items() if "进度卡片 "+token in t),None)
    subprocess.Popen([browsers[browser],"--app="+Path("进度卡片.html").resolve().as_uri()+"#"+token])
    for _ in range(80):
        time.sleep(.2)
        h=find()
        if h:break
    assert h
    try:
        time.sleep(1)
        with patch.object(nq,"solve",side_effect=[("B",""),("AC",""),("A","")]) as solve:
            smart.run(h,dict(base="",key="",model="",background=True),4,"auto",threading.Event(),print)
        data=nq.helper(h)
        assert solve.call_count==3
        assert any(c["name"]=="LAB PASS" for c in data["nodes"]),data["nodes"]
        print(browser,"PASS")
    finally:
        if find()==h:u.PostMessageW(h,16,0,0)

if __name__=="__main__":
    for browser in browsers:check(browser)
