import unittest
from unittest.mock import Mock, patch
from PIL import Image
import sheet,smart,solver


def row(text,y,x=40):
    return (text,x,y,x-5,y-7,x+10,y+7)


class SheetTests(unittest.TestCase):
    def setUp(self):
        self.rows=[row("多选题（每题2分）",20)]
        for i in range(2):
            y=55+i*200
            self.rows.append(row(f"{11+i}·选择符合的选项",y))
            for j,key in enumerate("ABCD"):
                self.rows.extend([row(key,y+35+j*40),row("内容"+key,y+36+j*40,96)])
        self.rows.extend([row("判断题",450),row("13，以下说法是否正确",490),
                          row("X错误",540,120),row("孑正确",540,450)])

    def test_group_and_reverse(self):
        items=sheet.split(self.rows,(600,600))
        self.assertEqual([i.number for i in items],[11,12,13])
        self.assertIn("D. 内容D",items[1].q.text)
        self.assertEqual(items[0].q.points["A"],(40,90))
        self.assertEqual(items[1].q.points["A"],(40,290))
        self.assertGreater(items[2].q.points["A"][0],items[2].q.points["B"][0])
        with self.assertRaises(ValueError):items[2].check("AB")
        with self.assertRaises(ValueError):items[0].check("A")

    def test_partial(self):
        self.assertEqual(len(sheet.split(self.rows[:14],(600,600))),1)
        self.assertEqual(len(sheet.split(self.rows[:-1],(600,600))),2)

    def test_kinds(self):
        self.assertEqual(solver.parse_answer('{"answer":"错误"}',"判断题")[0],"B")
        self.assertEqual(solver.parse_answer('{"answer":true}',"判断题")[0],"A")
        self.assertEqual(solver.parse_answer('{"answer":["A","D"]}',"多选题")[0],"AD")
        self.assertEqual(solver.parse_answer('{"answer":"A、C"}',"多选题")[0],"AC")

    def test_visual_crops_and_clicks(self):
        view=Image.new("RGB",(600,600))
        page=Mock()
        with patch("smart.chat",side_effect=['{"answer":"AC"}','{"answer":"BD"}','{"answer":"错误"}']) as model:
            smart.run_sheet(page,view,self.rows,("url","name","key"),True,"auto",3,Mock(),Mock())
        self.assertEqual([c.args[0] for c in page.choose.call_args_list],list("ACBDB"))
        self.assertTrue(all(c.args[-1].height<200 for c in model.call_args_list))
        page.scan.assert_not_called()

    def test_skip_incomplete_first(self):
        rows=self.rows[:2]+self.rows[4:]
        issues=[]
        items=sheet.split(rows,(600,600),issues=issues)
        self.assertEqual([item.number for item in items],[12,13])
        self.assertIn("11",issues[0])
        self.assertTrue(sheet.is_sheet(self.rows[4:19]))

    def test_missing_numbers(self):
        rows=[row("判断题",20),row("这是一条判断题",55),row("√正确",90),row("X错误",90,120),
              row("这是第二道判断题",155),row("正确",190),row("错误",190,120)]
        items=sheet.split(rows,(600,400))
        self.assertEqual(len(items),2)
        self.assertTrue(items[0].q.text.startswith("屏内第 1 题"))
        self.assertEqual(items[1].q.points["B"][1],190)

    def test_detached_number_and_three_options(self):
        rows=[row("单选题",10),row("21",40),row("请选择正确选项",40,60),
              row("A甲",80),row("B乙",115),row("C丙",150)]
        self.assertFalse(sheet.split(rows,(600,210)))
        items=sheet.split(rows,(600,210),bottom=True)
        self.assertEqual(items[0].number,21)
        self.assertIn("请选择正确选项",items[0].q.text)
        self.assertIn("C. 丙",items[0].q.text)

    def test_do_not_click_unresolved(self):
        page=Mock()
        events=Mock()
        with patch("sheet.recognize",return_value=[]),self.assertRaisesRegex(ValueError,"未点击"):
            smart.run_sheet(page,Image.new("RGB",(500,300)),[],(),False,"auto",1,Mock(),events,True)
        page.choose.assert_not_called()

class ScrollIdentityTests(unittest.TestCase):
    def setUp(self):
        from PIL import ImageDraw
        self.first=Image.new("RGB",(320,175),"white")
        d=ImageDraw.Draw(self.first)
        d.text((30,20),"Question test card",fill="black")
        d.text((30,90),"True             False",fill="black")
        self.full=Image.new("RGB",(320,380),"white")
        self.full.paste(self.first)
        self.prefix=sheet.split([row("16.第一道题",25),row("正确",90),row("错误",90,150)],self.first.size)
        self.tail=[row("17.第二道题",100),row("正确",145),row("错误",145,150)]

    def test_keep_initial_when_long_ocr_loses_it(self):
        with patch("sheet.recognize",return_value=self.tail) as recognize:
            result,_=sheet.extend(self.first,self.full,self.prefix)
            self.assertEqual([q.number for q in result],[16,17])
            cut=self.prefix[0].q.bounds[3]
            self.assertEqual(recognize.call_args.args[0].height,self.full.height-cut)
            self.assertEqual(result[1].q.points["A"][1],145+cut)

    def test_temporary_to_printed(self):
        prefix=sheet.split([row("第一道完整判断题",25),row("正确",90),row("错误",90,150)],self.first.size)
        with patch("sheet.recognize",return_value=self.tail):
            items,_=sheet.extend(self.first,self.full,prefix)
        self.assertTrue(items[0].q.text.startswith("屏内第 1 题"))
        self.assertEqual(items[1].number,17)

    def test_shift_rebases_positions(self):
        moved=Image.new("RGB",self.full.size,"white")
        moved.paste(self.first,(0,30))
        items=sheet.relocate(self.first,moved,self.prefix)
        self.assertEqual(items[0].q.points["A"][1],120)
        self.assertEqual(self.prefix[0].q.points["A"][1],90)

    def test_changed_page_and_duplicates(self):
        for case in ("blank","duplicate"):
            im=Image.new("RGB",self.full.size,"white")
            if case=="duplicate":
                im.paste(self.first,(0,10))
                im.paste(self.first,(0,175))
                # Both copies must fall inside the local search window.
                original=Image.new("RGB",(320,600),"white")
                original.paste(self.first)
            else:
                original=self.first
            with self.assertRaises(ValueError):
                sheet.relocate(original,im,self.prefix)

    def test_skip_prevention(self):
        for rows in [[row("18.跳号的题目",100),*self.tail[1:]],
                     [row("A.不完整选项",40),*self.tail]]:
            with patch("sheet.recognize",return_value=rows):
                items,issues=sheet.extend(self.first,self.full,self.prefix)
                self.assertEqual([q.number for q in items],[16])
                self.assertTrue(issues)
