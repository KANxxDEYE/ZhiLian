from browser_stress import browsers,windows,u,nq,smart,Path,threading,secrets,time,patch,subprocess

def test(browser):
    token=secrets.token_hex(8)
    def find():
        return next((h for t,h in windows().items() if '行内填空 '+token in t),None)
    subprocess.Popen([browsers[browser],'--app='+Path('行内填空.html').resolve().as_uri()+'#'+token])
    for _ in range(60):
        time.sleep(.2)
        h=find()
        if h:break
    assert h
    try:
        time.sleep(1)
        print(browser)
        profile=dict(base='',key='',model='',background=True,direct=True,allow_fill=True)
        for attempt in range(5):
            try:
                data=nq.helper(h)
                if data:break
            except nq.SnapshotUnavailable:
                if attempt==4:raise
            time.sleep(.55)
        print([(v["role"],v["name"],v["x"],v["y"]) for v in data["nodes"]])
        def mock_answer(*args):
            prompt=args[-1]
            if '红楼梦' in prompt:
                assert '作者是____。' in prompt
                return '{"answers":["曹雪芹"]}'
            assert '中国的首都是____，东方明珠位于____市。' in prompt
            return '{"answers":["北京","上海"]}'
        with patch.object(nq,'chat',side_effect=mock_answer) as chat,patch.object(smart,'grab',side_effect=AssertionError('unexpected WGC')):
            smart.run(h,profile,5,'auto',threading.Event(),print)
        data=nq.helper(h)
        assert any(c['name']=='LAB PASS' for c in data['nodes'])
        assert any(c['role']=='Edit' and c['filled'] for c in data['nodes'])
        assert chat.call_count==2
        print(browser,'PASS')
    finally:
        if find()==h:u.PostMessageW(h,16,0,0)
if __name__=='__main__':
    for b in browsers:test(b)
