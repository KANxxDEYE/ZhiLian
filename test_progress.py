from unittest import TestCase
from PIL import Image,ImageDraw
from unittest.mock import patch
import native_quiz,smart,sheet

class ProgressTests(TestCase):
    def setUp(self):
        self.im=Image.new("RGB",(520,430),"white")
        draw=ImageDraw.Draw(self.im)
        self.rows=[("单选题 · 第 1/10 题",50,30,40,20,260,40),("选择一个选项",50,67,40,60,230,76)]
        for i,s in enumerate(["甲","乙","丙","丁"]):
            y=125+55*i
            draw.ellipse((70,y-12,94,y+12),outline="#cbd5e1")
            draw.text((79,y-6),"ABCD"[i],fill="black")
            self.rows.append((s,112,y,104,y-8,120,y+8))
        self.rows.append(("确认答案",200,374,190,365,270,383))

    def test_badges(self):
        with patch("smart.recognize",return_value=self.rows):
            _,q,error=smart.inspect_image(self.im)
        self.assertIsNone(error)
        self.assertEqual(list(q.points),"A B C D".split())
        self.assertIn("D. 丁",q.text)
        self.assertNotIn("确认答案",q.text)

    def test_conflict(self):
        self.rows.append(("C",82,180,77,173,87,187))
        with self.assertRaisesRegex(ValueError,"不一致"):sheet.progress_card(self.im,self.rows)
        self.assertIsNone(sheet.progress_card(self.im,self.rows[:-2]))

    def test_control_progress(self):
        nodes=[dict(role="Text",name=n,enabled=True,filled=False,selected=False) for n in
               ["单选题 · 第 1/10 题 · 第2章","请选择","A","甲","B","乙","C","丙","D","丁","确认答案"]]
        tasks,button=native_quiz.parse_nodes(nodes)
        self.assertEqual(len(tasks),1)
        self.assertEqual(tasks[0].controls["D"]["display"],"丁")
        self.assertIsNone(button)

    def test_counter_card(self):
        rows=[("单选题 4/20",250,30,200,20,320,40),self.rows[1]]
        for i,letter in enumerate("ABCD"):
            y=125+55*i
            rows.extend([(letter+"、",15,y,6,y-8,25,y+8),("选项"+str(i),66,y,40,y-8,145,y+8)])
        rows += [("题目解析",25,342,5,332,94,350),("参考答案：A",36,378,5,368,139,390)]
        with patch("smart.recognize",return_value=rows):
            _,q,err=smart.inspect_image(self.im)
        self.assertIsNone(err)
        self.assertEqual(q.counter,(4,20))
        self.assertIn("D. 选项3",q.text)
        self.assertNotIn("解析",q.text)
        self.assertNotIn("参考答案",q.text)
        self.assertLessEqual(q.bounds[3],332)

    def test_counter_wait_next(self):
        from unittest.mock import Mock
        from question import Question
        stop=Mock()
        stop.wait.return_value=False
        def frame(n):
            q=Question(f"第 {n} 题 · 单选题  问题{n}\nA. 甲\nB. 乙",{"A":(40,100),"B":(40,150)},(0,0,520,260))
            q.counter=(n,20)
            return [],q,None
        first=self.im
        second=Image.new("RGB",self.im.size,"#eeeeee")
        with patch.object(smart,"viewport",return_value=(0,0,520,430)),patch.object(smart,"guard"),patch.object(smart,"position"),patch.object(smart,"grab",side_effect=[first,first,first,second,second]),patch.object(smart,"inspect_image",side_effect=[frame(4),frame(4),frame(5),frame(5)]),patch.object(smart,"solve",return_value=("A","")),patch.object(smart.LongPage,"scan",side_effect=AssertionError("不应滚动")),patch.object(smart.LongPage,"choose") as choose:
            smart.run(12,dict(direct=False,mode=0,base="",model="",key=""),2,"auto",stop,Mock())
            self.assertEqual(choose.call_count,2)
            self.assertTrue(all(c.args[0]=="A" for c in choose.call_args_list))

    def test_judgment_missed_second_line(self):
        im=Image.new("RGB",(405,500),"white")
        draw=ImageDraw.Draw(im)
        for y in [180,228]:
            draw.ellipse((381,y-9,399,y+9),outline="#cacaca",width=2)
        rows=[("判断题1/5",175,63,165,55,244,72),("0=",380,68,379,63,398,71),
              ("第一行",20,108,10,99,85,118),("第二行",20,132,10,122,85,142),
              ("A、正确",24,180,18,170,91,188),("参考答：B",18,336,12,330,90,342)]
        with patch("sheet.recognize",return_value="B、错误\nB、错误") as ocr:
            _,q,err=sheet.counter_card(im,rows)
        self.assertIsNone(err)
        ocr.assert_called_once()
        self.assertEqual(q.counter,(1,5))
        self.assertEqual(q.points,{"A":(390,180),"B":(390,228)})
        self.assertIn("第一行第二行",q.text)
        self.assertNotIn("参考",q.text)
        self.assertNotIn("0=",q.text)
        with patch("sheet.recognize",return_value=""):
            _,bad,err=sheet.counter_card(im,rows,False)
            self.assertIsNone(bad)
            self.assertIsInstance(err,sheet.CounterError)

    def test_judgment_reverse_labels(self):
        rows=[("判断题 2/5",155,26,150,20,240,36),("请判断下列说法",20,72,10,62,150,80),
              ("A、错误",20,120,10,110,90,130),("B、正确",20,170,10,160,90,180),
              ("题目解析",20,220,10,210,90,230)]
        _,q,err=sheet.counter_card(Image.new("RGB",(400,400),"white"),rows)
        self.assertIsNone(err)
        self.assertEqual(q.points["A"][1],170)
        self.assertEqual(q.points["B"][1],120)

    def test_counter_footer_once(self):
        from unittest.mock import Mock
        from question import Question,NEXT
        stop=Mock()
        stop.wait.return_value=False
        def frame(n):
            q=Question(f"第 {n} 题 · 判断题  题干{n}\nA. 正确\nB. 错误",{"A":(385,100),"B":(385,150),NEXT:(255,390)},(0,0,400,220))
            q.counter=(n,5)
            return [],q,None
        first=Image.new("RGB",(400,430),"white")
        marked=first.copy()
        ImageDraw.Draw(marked).ellipse((380,145,390,155),fill="#4285fc")
        second=Image.new("RGB",first.size,"#f0f0ff")
        with patch.object(smart,"viewport",return_value=(0,0,400,430)),patch.object(smart,"guard"),patch.object(smart,"position"),patch.object(smart,"grab",side_effect=[first,first,marked,marked,second,second]),patch.object(smart,"inspect_image",side_effect=[frame(1),frame(1),frame(2),frame(2)]),patch.object(smart,"solve",return_value=("B","")),patch.object(smart.LongPage,"choose") as choose:
            smart.run(12,dict(direct=False,mode=0,base="",model="",key=""),2,"auto",stop,Mock())
            self.assertEqual([c.args[0] for c in choose.call_args_list],["B",NEXT,"B"])
