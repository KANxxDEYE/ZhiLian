from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from profiles import Profiles
from question import parse
from app import App


def line(s,y,x=100):
    return (s,x,y,x-5,y-8,x+110,y+8)


class AutoTests(TestCase):
    def test_question(self):
        rows = [line("浏览器",10),line("第1题",100),line("选出正确答案",140),
                line("A.选项甲",180),line("甲的第二行",205),line("（b）选项乙",240),line("下一题",300)]
        q = parse(rows,(600,400))
        self.assertIn("A. 选项甲甲的第二行",q.text)
        self.assertNotIn("浏览器",q.text)
        self.assertEqual(q.points,{"A":(100,180),"B":(100,240),"下一题":(100,300)})
        with self.assertRaises(ValueError): parse(rows+[line("A.重复",340)],(600,400))
        with self.assertRaises(ValueError): parse(rows[:5],(600,400))

    def test_profiles(self):
        with TemporaryDirectory() as d:
            path = Path(d)/"config"
            with patch("app.Profiles",side_effect=lambda:Profiles(path)), patch("app.simpledialog.askstring",side_effect=["模型一","模型二"]),patch("app.messagebox.askyesno",return_value=True):
                a=App()
                a.withdraw()
                a.key.insert(0,"test-secret")
                a.mode.current(1)
                a.save_profile()
                a.address.set("https://localhost/v1")
                self.assertFalse(a.key.get())
                a.save_profile()
                a.profile.set("模型一")
                a.load_profile()
                a.destroy()
                self.assertNotIn(b"test-secret",path.read_bytes())
                b=App()
                b.withdraw()
                self.assertEqual(b.profile.get(),"模型一")
                self.assertEqual(b.key.get(),"test-secret")
                self.assertEqual(b.mode.current(),1)
                b.delete_profile()
                self.assertEqual(b.profile.get(),"模型二")
                self.assertEqual(b.address.get(),"https://localhost/v1")
                b.destroy()
