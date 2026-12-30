from browser_stress import browsers,windows,u,nq,smart,Path,threading,secrets,time,patch,subprocess

def test(browser):
    token=secrets.token_hex(8)
    def find():
        return next((h for t,h in windows().items() if '混合练习 '+token in t),None)
    subprocess.Popen([browsers[browser],'--app='+Path('混合练习.html').resolve().as_uri()+'#'+token])
    for _ in range(60):
        time.sleep(.2)
        h=find()
        if h:break
    assert h
    try:
        time.sleep(1)
        print(browser)
        run=subprocess.run
        def diagnostic(*a,**kw):
            proc=run(*a,**kw)
            if proc.returncode:print('reader',proc.returncode,proc.stderr)
            return proc
        def solve(*args):
            return {'单选题':'B','判断题':'A','多选题':'BCD'}[args[-1][1:4]],''
        with patch.object(subprocess,'run',diagnostic),patch.object(nq,'solve',solve),patch.object(nq,'chat',side_effect=['{"answers":["一","二"]}','{"answer":"采样测试正文"}']):
            smart.run(h,dict(base='',key='',model='',background=True),4,'auto',threading.Event(),print)
        time.sleep(1)
        assert any(c['name']=='LAB PASS' for c in nq.helper(h)['nodes'])
        print(browser,'PASS')
    finally:
        if find()==h:u.PostMessageW(h,16,0,0)
if __name__=='__main__':
    for b in browsers:test(b)
