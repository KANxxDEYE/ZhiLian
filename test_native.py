import base64
import json
import unittest
from unittest.mock import patch,Mock
import native_quiz as n


def node(role,name,**flags):
    return dict(id=0,role=role,name=name,enabled=True,visible=False,**{"filled":False,"selected":False,**flags})


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.profile=dict(base="https://example.invalid",model="test",key="")
        self.nodes=[node("Text","1. 多选题 哪些数是偶数？"),node("CheckBox","A. 12"),node("CheckBox","B. 17"),node("CheckBox","C. 20"),
            node("Text","2. 判断题 地球绕太阳公转。"),node("RadioButton","错误"),node("RadioButton","正确"),
            node("Text","3. 填空题 中国的首都是____。"),node("Edit","第3题答案"),
            node("Text","4. 简答题 原样写出以下内容。"),node("Edit","第4题答案")]
        for i,c in enumerate(self.nodes):c["id"]=i
        self.actions=[]
        self.events=[]
        self.stop=Mock()
        self.stop.wait.return_value=False
        self.stub=patch("native_quiz.guard").start()
        self.addCleanup(patch.stopall)

    def execute(self,action="auto",count=4):
        def fake(hwnd,c=None,value=None):
            if c is None:return {"web":True,"nodes":self.nodes}
            self.actions.append((c["id"],value))
            c["filled" if c["role"]=="Edit" else "selected"]=True
        with patch.object(n,"helper",side_effect=fake):
            return n.run(12,self.profile,count,action,self.stop,lambda *args:self.events.append(args),lambda f,*args:f())

    def test_full(self):
        with patch.object(n,"solve",side_effect=[("AC",""),("A","")]),patch.object(n,"chat",side_effect=['{"answers":["北京"]}','{"answers":["春天 / Spring + 2026！"]}']):
            self.assertTrue(self.execute())
        self.assertEqual(self.actions,[(1,None),(3,None),(6,None),(8,"北京"),(10,"春天 / Spring + 2026！")])
        self.assertIn(("progress",(4,4)),self.events)
        with patch.object(n,"chat") as chat:
            self.execute()
            chat.assert_not_called()
        self.assertEqual(len(self.actions),5)

    def test_protected(self):
        for title in ("密码","搜索","账号","验证码","用户评论"):
            self.assertEqual(n.parse_nodes([node("Text","1. 填空题"),node("Edit",title)])[0],[])
        self.assertFalse(n.parse_nodes([node("Text","登录"),node("Edit","请输入")])[0])

    def test_preview(self):
        self.execute("scan")
        self.assertEqual(self.actions,[])
        self.assertIn(("source","浏览器控件"),self.events)

    def test_multiple_blanks(self):
        self.nodes=self.nodes[7:9]+[node("Edit","第2空")]
        with patch.object(n,"chat",return_value='{"answers":["北京"]}'):
            with self.assertRaises(ValueError):self.execute()
        self.assertFalse(self.actions)
        with patch.object(n,"chat",return_value='{"answers":["  A-1 / 中文  ","？+%"]}'):
            self.execute(count=1)
        self.assertEqual(self.actions,[(8,"  A-1 / 中文  "),(0,"？+%")])

    def test_during_response(self):
        self.nodes=self.nodes[7:9]
        def change(*args):
            self.nodes[1]["filled"]=True
            return '{"answers":["北京"]}'
        with patch.object(n,"chat",side_effect=change):
            with self.assertRaises(ValueError):self.execute()
        self.assertFalse(self.actions)

    def test_no_write(self):
        self.nodes=self.nodes[7:9]
        self.profile["allow_fill"]=False
        self.execute()
        self.assertFalse(self.actions)
        with patch.object(n,"chat",return_value='{"answers":["北京"]}'):
            self.execute("solve")
        self.assertFalse(self.actions)

    def test_protocol(self):
        with patch.object(n.subprocess,"run",return_value=Mock(returncode=10)) as invoke:
            with self.assertRaisesRegex(ValueError,"内容未匹配"):
                n.helper(123,self.nodes[10],"你好！\nA+1 = 2")
            encoded=invoke.call_args.kwargs["input"].splitlines()
            self.assertEqual(base64.b64decode(encoded[1]).decode(),"你好！\nA+1 = 2")

    def test_no_controls(self):
        self.nodes=[node("Text","普通页面")]
        self.assertFalse(self.execute())

    def test_background_changes(self):
        self.profile["background"]=True
        for document,identity in [("second","a"),("first","b")]:
            def snapshot(doc,token):
                return dict(web=True,document=doc,nodes=[dict(c,identity=token) for c in self.nodes])
            with patch.object(n,"helper",side_effect=[snapshot("first","a"),snapshot(document,identity)]) as helper, patch.object(n,"solve",return_value=("A","")):
                with self.assertRaisesRegex(ValueError,"变化|替换"):
                    n.run(12,self.profile,1,"auto",self.stop,lambda *a:None,lambda fn,*a:fn())
                self.assertEqual(helper.call_count,2)
        self.stub.assert_not_called()

    def test_background_no_visual_fallback(self):
        import smart
        with patch.object(n,"run",return_value=False),patch.object(smart,"grab") as grab:
            with self.assertRaisesRegex(ValueError,"前台识别"):
                smart.run(12,{"background":True},1,"auto",self.stop,lambda *a:None)
            grab.assert_not_called()

    def test_background_requires_document(self):
        for web,doc in [(False,"x"),(True,"")]:
            with patch.object(n,"helper",return_value=dict(web=web,document=doc,nodes=self.nodes)):
                with self.assertRaises(ValueError):n.read(12,{})

    def test_snapshot_retry_only_on_read(self):
        self.profile["background"]=True
        snap=dict(web=True,document="same",nodes=[dict(c,identity=str(c["id"])) for c in self.nodes])
        with patch.object(n,"helper",side_effect=[n.SnapshotUnavailable("loading"),snap]) as helper:
            self.assertTrue(n.run(12,self.profile,1,"scan",self.stop,lambda *a:None,lambda fn,*a:fn()))
            self.assertEqual(helper.call_count,2)
        with patch.object(n,"helper",side_effect=n.SnapshotUnavailable("loading")) as helper:
            with self.assertRaises(n.SnapshotUnavailable):
                n.run(12,self.profile,1,"scan",self.stop,lambda *a:None,lambda fn,*a:fn())
            self.assertEqual(helper.call_count,4)
        with patch.object(n,"helper",side_effect=[snap,snap,ValueError("unconfirmed")]) as helper,patch.object(n,"solve",return_value=("A","")):
            with self.assertRaisesRegex(ValueError,"unconfirmed"):
                n.run(12,self.profile,1,"auto",self.stop,lambda *a:None,lambda fn,*a:fn())
            self.assertEqual(helper.call_count,3)

    def test_cancel_snapshot_retry(self):
        self.profile["background"]=True
        self.stop.wait.side_effect=[False,True,True]
        with patch.object(n,"helper",side_effect=n.SnapshotUnavailable("loading")) as helper:
            with self.assertRaisesRegex(ValueError,"已停止"):
                n.run(12,self.profile,1,"scan",self.stop,lambda *a:None,lambda fn,*a:fn())
            self.assertEqual(helper.call_count,1)

    def test_mixed_cards_and_explanation(self):
        data=[node("Text",s) for s in ("多选题","11.","修改器有哪些","第2章","A","推力","B","扭曲","判断题","16. 命题","× 错误","√ 正确","名词解释","26.","全局超级采样","第6章")]
        data.append(node("Edit","可在此作答，也可在纸上/心里作答后直接查看参考答案"))
        tasks,_=n.parse_nodes(data)
        self.assertEqual([t.kind for t in tasks],["多选题","判断题","简答题"])
        self.assertIn("B. 扭曲",tasks[0].text)
        self.assertEqual(tasks[1].controls["A"]["display"],"正确")
        self.assertNotIn("第6章",tasks[2].text)
        self.assertTrue(tasks[0].controls["A"]["readonly"])

    def test_single_response_retry(self):
        self.nodes=[node("Text","26. 全局超级采样"),node("Edit","可在此作答，也可在纸上/心里作答后直接查看参考答案")]
        with patch.object(n,"chat",side_effect=['{"answers":["甲","乙"]}','{"answer":"说明文字"}']) as chat:
            self.execute(count=1)
        self.assertEqual(self.actions,[(0,"说明文字")])
        self.assertNotIn("第2框",chat.call_args_list[0].args[-1])
        self.assertEqual(chat.call_count,2)

    def test_unknown_not_retried(self):
        self.nodes=self.nodes[7:9]
        with patch.object(n,"chat",return_value='{"answers":[]}') as chat:
            with self.assertRaisesRegex(ValueError,"未给出确定答案"):self.execute()
        self.assertEqual(chat.call_count,1)
        self.assertFalse(self.actions)

    def test_readonly_button(self):
        self.nodes=[node("Text","1. 哪个是长度单位？"),node("Button","A秒"),node("Button","B米"),node("Button","提交")]
        with patch.object(n,"solve",return_value=("B","")):
            self.assertTrue(self.execute(count=1))
        self.assertFalse(self.actions)
        self.assertTrue(any("未点击" in str(v) for k,v in self.events))

    def test_card_invoke_unconfirmed_no_repeat(self):
        self.profile["background"]=True
        controls=[node("Text","1. 选择正确项"),node("ChoiceInvoke","A 甲"),node("ChoiceInvoke","B 乙"),node("Button","提交试卷")]
        def fake(hwnd,c=None,value=None):
            if c is not None:
                self.actions.append((c["role"],c["name"]))
                return
            return dict(web=True,document="one",nodes=[dict(v,id=i,identity=str(i)) for i,v in enumerate(controls)])
        with patch.object(n,"helper",side_effect=fake),patch.object(n,"solve",return_value=("A","")):
            with self.assertRaisesRegex(ValueError,"未重复点击"):
                n.run(12,self.profile,1,"auto",self.stop,lambda *a:None,lambda fn,*a:fn())
        self.assertEqual(self.actions,[("ChoiceInvoke","A 甲")])

    def test_cards_existing_and_preview(self):
        self.nodes=[node("Text","2. 太阳是恒星。"),node("ChoiceInvoke","√ 正确",selected=True),node("Text","正确"),node("ChoiceInvoke","X 错误"),node("Text","错误")]
        with patch.object(n,"solve") as solve:
            self.execute()
            solve.assert_not_called()
        self.nodes[1]["selected"]=False
        with patch.object(n,"solve",return_value=("B","")):
            self.execute("solve")
        self.assertEqual(self.actions,[])

    def test_card_changed_during_solve(self):
        self.nodes=[node("Text","1. 选择正确项"),node("ChoiceInvoke","A 甲"),node("ChoiceInvoke","B 乙")]
        def solve(*args):
            self.nodes[2]["selected"]=True
            return "A",""
        with patch.object(n,"solve",side_effect=solve):
            with self.assertRaisesRegex(ValueError,"选中状态"):self.execute()
        self.assertFalse(self.actions)

    def test_next_names_and_ambiguity(self):
        for name in ("下一题","下 一 题 →","下一題","Next question","下题"):
            self.assertIsNotNone(n.parse_nodes([node("Button",name)])[1])
        for name in ("上一题","标记","确认答案","提交后进入下一题","下一题并交卷"):
            self.assertIsNone(n.parse_nodes([node("Button",name)])[1])
        self.assertIsNone(n.parse_nodes([node("Button","下一题"),node("Button","下一题")])[1])
        self.assertIsNone(n.parse_nodes([dict(node("Button","下一题"),enabled=False)])[1])

    def test_no_repeat_on_stalled_next(self):
        self.nodes=self.nodes[:4]+[node("Button","下一题")]
        self.nodes[1]["selected"]=True
        with self.assertRaisesRegex(ValueError,"没有读到新题干"):self.execute()
        self.assertEqual(len(self.actions),1)

    def test_last_requested_question_does_not_turn(self):
        self.nodes=self.nodes[:4]+[node("Button","下一题")]
        with patch.object(n,"solve",return_value=("A","")):self.execute(count=1)
        self.assertEqual(self.actions,[(1,None)])
        self.execute("scan")
        self.assertEqual(len(self.actions),1)

    def test_inline_unnamed(self):
        self.nodes=[node("Text","6.",x=52,y=81),node("Text","《红楼梦》的作者是",x=66,y=81),
                    node("Edit","",x=215,y=75,height=30),node("Text","。",x=313,y=81)]
        task=n.parse_nodes(self.nodes)[0][0]
        self.assertEqual(task.stem,"6.《红楼梦》的作者是____。")
        self.assertEqual(task.controls["1"]["name"],"")
        self.nodes[2]["y"]=240
        self.assertFalse(n.parse_nodes(self.nodes)[0])

    def test_inline_multiple_and_partial(self):
        self.nodes=[node("Text","7. 首都是",x=10,y=80),node("Edit","",x=120,y=75,filled=True),
                    node("Text","，东方明珠位于",x=220,y=80),node("Edit","",x=330,y=75),
                    node("Text","市。",x=440,y=80),node("Button","下一题")]
        task=n.parse_nodes(self.nodes)[0][0]
        self.assertEqual(task.stem,"7. 首都是____，东方明珠位于____市。")
        with patch.object(n,"chat") as chat:
            self.execute()
            chat.assert_not_called()
        self.assertFalse(self.actions)

    def test_inline_protected(self):
        for text in ["6. 您的密码是","6. 登录账号是","6. 验证码是"]:
            self.assertFalse(n.parse_nodes([node("Text",text,x=10,y=80),node("Edit","",x=120,y=78),node("Text","。",x=210,y=80)])[0])

    def test_progress_without_explanation(self):
        for prefix in [("（Ａ）","（Ｂ）"),("(a)","(b)"),("a. ","b. ")]:
            nodes=[node("Text","单选题 1/3"),node("Text","哪个是长度单位？"),
                   node("ChoiceInvoke",prefix[0]+"秒"),node("ChoiceInvoke",prefix[1]+"米"),
                   node("Button","下一题 →")]
            tasks,nxt=n.parse_nodes(nodes)
            self.assertEqual(len(tasks),1)
            self.assertEqual(tasks[0].counter,(1,3))
            self.assertEqual(tasks[0].controls["B"]["display"],"米")
            self.assertIs(nxt,nodes[-1])

    def test_reverse_prefixed_judgment(self):
        task=n.parse_nodes([node("Text","判断题 3/3"),node("Text","一小时有六十分钟。"),
                            node("RadioButton","(A) 错误"),node("RadioButton","(B) 正确")])[0][0]
        self.assertEqual(task.kind,"判断题")
        self.assertEqual(task.controls["A"]["name"],"(B) 正确")
        self.assertIn("A. 正确",task.text)

    def test_counter_does_not_merge_numbered_questions(self):
        tasks,_=n.parse_nodes([node("Text","单选题 1/3")]+self.nodes[:7])
        self.assertEqual(len(tasks),2)
        self.assertFalse(any(hasattr(t,"counter") for t in tasks))

    def test_missing_card_letter(self):
        nodes=[node("Text","单选题 1/3"),node("Text","以下哪项正确？"),
               node("ChoiceInvoke","(a) 甲"),node("ChoiceInvoke","(c) 丙")]
        self.assertFalse(n.parse_nodes(nodes)[0])

    def test_manual_selection_while_waiting(self):
        for role in ("RadioButton","CheckBox"):
            self.nodes=[node("Text","1. 哪项正确？"),node(role,"A. 甲"),node(role,"B. 乙")]
            def changed(*args):
                self.nodes[2]["selected"]=True
                return "A",""
            with patch.object(n,"solve",side_effect=changed):
                with self.assertRaisesRegex(ValueError,"选中状态"):self.execute(count=1)
            self.assertFalse(self.actions)
