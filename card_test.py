from browser_stress import browsers,windows,u,nq,smart,Path,threading,secrets,time,patch,subprocess

def test(browser):
    token=secrets.token_hex(8)
    def find():
        return next((h for t,h in windows().items() if '卡片模拟 '+token in t),None)
    subprocess.Popen([browsers[browser],'--app='+Path('卡片模拟.html').resolve().as_uri()+'#'+token])
    for _ in range(60):
        time.sleep(.2)
        h=find()
        if h:break
    assert h
    try:
        time.sleep(1)
        print(browser)
        profile=dict(base='',key='',model='',background=True,direct=True,allow_fill=True)
        def run():
            smart.run(h,profile,3,'auto',threading.Event(),print)
        with patch.object(nq,'solve',side_effect=[('B',''),('A',''),('AC','')]) as solve,patch.object(smart,'grab',side_effect=AssertionError('unexpected WGC')):
            run()
            run()
            assert solve.call_count==3
        data=nq.helper(h)
        print([(n["name"],n["selected"]) for n in data["nodes"] if n["role"]=="ChoiceInvoke"])
        assert any(c['name']=='LAB 1,4,6,8' for c in data['nodes'])
        print(browser,'PASS')
    finally:
        if find()==h:u.PostMessageW(h,16,0,0)
if __name__=='__main__':
    for b in browsers:test(b)
