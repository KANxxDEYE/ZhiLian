from http.server import HTTPServer,BaseHTTPRequestHandler
from unittest import TestCase
from unittest.mock import Mock
import threading
import json
import urllib.error
from PIL import Image
from solver import chat, models
from smart import retry,visual,Finished


class SmartTests(TestCase):
    def test_visual(self):
        data=dict(state="question",stem="一加一",options=[dict(label="A",text="一",x=200,y=300),
                  dict(label="B",text="二",x=210,y=400)],answer="B",reason="相加")
        rows=[("一",215,312,210,300,250,330),("二",220,409,215,399,255,420),("下一题",500,800)]
        q,a,_=visual(json.dumps(data),(1000,1000),rows,None)
        self.assertEqual(q.points,{"A":(215,312),"B":(220,409),"下一题":(500,800)})
        self.assertEqual(a,"B")
        with self.assertRaises(ValueError):visual(json.dumps(data),(1000,1000),[],None)
        with self.assertRaises(Finished):visual('{"state":"end"}',(10,10),[],None)
        data["options"][0]["x"]=1100
        with self.assertRaises(ValueError):visual(json.dumps(data),(1000,1000),rows,None)

    def test_retries(self):
        request=Mock(side_effect=[TimeoutError(),ConnectionError(),"ok"])
        self.assertEqual(retry(request,Mock(),Mock()),"ok")
        self.assertEqual(request.call_count,3)
        request=Mock(side_effect=urllib.error.HTTPError("url",401,"bad",{},None))
        with self.assertRaises(urllib.error.HTTPError):retry(request,Mock(),Mock())
        self.assertEqual(request.call_count,1)

    def test_model_center(self):
        received=[]
        class Handler(BaseHTTPRequestHandler):
            def respond(self,data):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())
            def do_GET(self):
                received.append((self.path,self.headers["Authorization"]))
                self.respond({"data":[{"id":"z"},{"id":"b"}]})
            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.respond({"choices":[{"message":{"content":"OK"}}]})
        with HTTPServer(("127.0.0.1",0),Handler) as server:
            url=f"http://127.0.0.1:{server.server_port}/v1"
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                self.assertEqual(models(url,"demo"),["b","z"])
                self.assertEqual(received[0],("/v1/models","Bearer demo"))
                self.assertEqual(chat(url,"z","demo","ping",Image.new("RGB",(128,128))),"OK")
                self.assertIn("image_url",received[1]["messages"][0]["content"][1])
            finally:server.shutdown()
