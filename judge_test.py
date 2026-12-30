from browser_stress import browsers,windows,u,nq,smart,Path,threading,secrets,time,patch,subprocess

def test(browser):
    token=secrets.token_hex(8)
    def find():
        return next((h for t,h in windows().items() if '判断切换 '+token in t),None)
    subprocess.Popen([browsers[browser],'--app='+Path('判断切换.html').resolve().as_uri()+'#'+token])
    for _ in range(60):
        time.sleep(.2)
        h=find()
        if h:break
    assert h
    try:
        time.sleep(1)
        print(browser)
        for _ in range(6):
            try:
                print([(n['role'],n['name']) for n in nq.helper(h)['nodes']])
                break
            except nq.SnapshotUnavailable:time.sleep(.45)
        profile=dict(base='',key='',model='',background=True,direct=True,allow_fill=True)
        with patch.object(nq,'solve',side_effect=[('B',''),('A','')]) as solve,patch.object(smart,'grab',side_effect=AssertionError('unexpected WGC')):
            smart.run(h,profile,2,'auto',threading.Event(),print)
        data=nq.helper(h)
        print([(n['role'],n['name']) for n in data['nodes']])
        assert any(c['name']=='记录 1-1,next,2-1' for c in data['nodes'])
        assert solve.call_count==2
        assert all('【判断题】' in call.args[-1] for call in solve.call_args_list)
        assert all('参考答案' not in call.args[-1] for call in solve.call_args_list)
        print(browser,'PASS')
    finally:
        if find()==h:u.PostMessageW(h,16,0,0)
if __name__=='__main__':
    for b in browsers:test(b)
