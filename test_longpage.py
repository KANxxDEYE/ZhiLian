from unittest import TestCase
from unittest.mock import patch, AsyncMock
from PIL import Image
import numpy as np
from longpage import locate, shift, LongPage


class LongPageTests(TestCase):
    def test_offsets(self):
        full = Image.fromarray(np.random.default_rng(3).integers(0,256,(900,320,3),dtype=np.uint8))
        views = [full.crop((0,y,320,y+500)) for y in (0,107,230,380,400)]
        self.assertEqual(shift(views[0],views[1]),107)
        self.assertEqual(shift(views[0],views[0]),0)
        page = LongPage(1,(320,500),(0,0,320,500),lambda:views[0],lambda *args:None,print)
        with patch("longpage.position"), patch.object(page,"step",side_effect=views+[views[-1]]):
            self.assertEqual(page.scan().tobytes(),full.tobytes())
        with self.assertRaises(ValueError):
            shift(views[0],views[-1])

    def test_labels(self):
        with patch("longpage.recognize",new_callable=AsyncMock) as mock:
            mock.return_value = [("Ａ．测试",12,34),("b、结果",55,66),("下一题",90,100)]
            self.assertEqual(locate(None)[1],{"A":(12,34),"B":(55,66),"下一题":(90,100)})
            mock.return_value.append(("A.重复",20,90))
            with self.assertRaises(ValueError):
                locate(None)

    def test_sticky_and_timer(self):
        from longpage import stitch
        full=np.random.default_rng(12).integers(0,256,(900,640,3),dtype=np.uint8)
        offsets=[0,118,240,360,400]
        frames=[]
        for i,y in enumerate(offsets):
            view=full[y:y+500].copy()
            view[:64]=30
            view[-54:]=220
            view[20:32,270:320]=i*42
            view[:,630:]=i*30
            frames.append(Image.fromarray(view))
        for a,b,c,d in zip(frames,frames[1:],offsets,offsets[1:]):
            self.assertEqual(shift(a,b),d-c)
        self.assertTrue(np.array_equal(np.asarray(stitch(frames,offsets))[64:-54,:630],full[64:-54,:630]))
        last=frames[-1].copy()
        last.paste("white",(274,20,320,32))
        self.assertEqual(shift(frames[-1],last),0)

    def test_blank_footer(self):
        full=np.random.default_rng(7).integers(0,256,(800,480),dtype=np.uint8)
        full[315:]=255
        self.assertEqual(shift(Image.fromarray(full[:500]),Image.fromarray(full[103:603])),103)

    def test_animation_retry(self):
        full=np.random.default_rng(3).integers(0,256,(800,400),dtype=np.uint8)
        before=Image.fromarray(full[:500])
        after=Image.fromarray(full[120:620])
        page=LongPage(1,(400,500),(0,0,400,500),lambda:after,lambda *args:None,lambda s:None)
        with patch.object(page,"step",return_value=Image.fromarray(full[::-1][:500])) as step:
            self.assertEqual(page.move(before,1)[1],120)
            step.assert_called_once()

    def test_correct_click_drift(self):
        from longpage import align_label
        canvas=Image.fromarray(np.random.default_rng(1).integers(0,256,(500,400),dtype=np.uint8))
        view=canvas.crop((0,100,400,400))
        self.assertEqual(align_label(canvas,view,80,250,153),150)
        self.assertIsNone(align_label(canvas,view,80,250,180))

    def test_more_than_thirty_steps_and_recalibration(self):
        full=Image.fromarray(np.random.default_rng(54).integers(0,256,(5200,310),dtype=np.uint8))
        calls=[]
        y=0
        def read():return full.crop((0,y,310,y+400))
        def step(n):
            nonlocal y
            calls.append(n)
            y=max(0,min(4800,y+n*(12 if y<1200 else 30)))
            return read()
        page=LongPage(1,(310,400),(0,0,310,400),read,lambda *args:None,lambda *_:None)
        page.start_visible=True
        page.complete=lambda im,make:page.offset>=4200
        with patch("longpage.position"), patch.object(page,"step",side_effect=step):
            result=page.scan()
        self.assertGreater(len(calls),30)
        self.assertLess(y,4800)
        self.assertEqual(calls[0],1)
        self.assertIn(4,calls)
        self.assertIn(3,calls)
        self.assertEqual(result.convert("L").tobytes(),full.crop((0,0,310,y+400)).tobytes())

    def test_switch_scroll_area(self):
        full=Image.fromarray(np.random.default_rng(74).integers(0,256,(740,310),dtype=np.uint8))
        y=0
        def read():return full.crop((0,y,310,y+400))
        def step(n):
            nonlocal y
            if page.anchor==page.anchors[1]:
                y=max(0,min(340,y+n*85))
            return read()
        page=LongPage(1,(310,400),(0,0,310,400),read,lambda *args:None,lambda *_:None)
        page.start_visible=True
        page.complete=lambda im,make:False
        with patch("longpage.position"), patch.object(page,"step",side_effect=step):
            result=page.scan()
        self.assertEqual(page.anchor,page.anchors[1])
        self.assertEqual(result.convert("L").tobytes(),full.tobytes())


    def test_preserve_visible_navigation(self):
        import smart
        from question import Question
        page=LongPage(1,(600,400),(0,0,600,400),None,None,None)
        page.offset=700
        q=Question("题干",{"A":(32,420),"B":(32,700)},(0,0,500,810))
        smart.configure_scan(page,[("第1题",10,10)])
        self.assertTrue(page.start_visible)
        with patch("smart.recognize",new_callable=AsyncMock,return_value=[("下一题",170,300)]),patch("smart.inspect_image",return_value=([],q,None)):
            self.assertTrue(page.complete(None,lambda:None))
            self.assertEqual(page.recognition[1].points["下一题"],(170,1000))
