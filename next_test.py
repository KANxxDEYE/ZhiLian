from browser_stress import browsers,windows,u,nq,smart,Path,threading,secrets,time,patch,subprocess

def test(browser):
    token=secrets.token_hex(8)
    def find():
        return next((h for t,h in windows().items() if '逐题练习 '+token in t),None)
    subprocess.Popen([browsers[browser],'--app='+Path('逐题练习.html').resolve().as_uri()+'#'+token])
    for _ in range(60):
        time.sleep(.2)
        h=find()
        if h:break
    assert h
    try:
        time.sleep(1)
        print(browser)
        profile=dict(base='',key='',model='',background=True,direct=True,allow_fill=True)
        with patch.object(nq,'solve',side_effect=[('B',''),('C','')]) as solve,patch.object(smart,'grab',side_effect=AssertionError('unexpected WGC')):
            smart.run(h,profile,5,'auto',threading.Event(),print)
        data=nq.helper(h)
        print([(n['role'],n['name']) for n in data['nodes']])
        assert any(c['name']=='标记 next,1-1,next,2-2' for c in data['nodes'])
        assert solve.call_count==2
        print(browser,'PASS')
    finally:
        if find()==h:u.PostMessageW(h,16,0,0)
if __name__=='__main__':
    for b in browsers:test(b)
