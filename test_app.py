import unittest
import threading
from unittest.mock import patch
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
from PIL import Image
import app
import solver


class Tests(unittest.TestCase):
    def test_api(self):
        received = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"choices":[{"message":{"content":'{"answer":"AC","reason":"ok"}'}}]}).encode())
        with HTTPServer(("127.0.0.1",0), Handler) as server:
            for image in (None, Image.new("RGB",(12,12))):
                threading.Thread(target=server.handle_request,daemon=True).start()
                self.assertEqual(solver.solve(f"http://127.0.0.1:{server.server_port}/v1","fake","",image,"test"),("AC","ok"))
        self.assertIn("test",received[0]["messages"][0]["content"])
        self.assertIn("image_url",received[1]["messages"][0]["content"][1])

    def test_invalid(self):
        for answer in ["", "AA","A, B","I","ABCDZ"]:
            with self.assertRaises(ValueError):
                solver.parse_answer(json.dumps({"answer":answer}))

    def test_auto(self):
        def run(frames, clicks):
            with patch.object(app,"grab",side_effect=[Image.new("RGB",(20,20),c) for c in frames]), patch.object(app,"solve",return_value=("AB","ok")), patch.object(app,"click",side_effect=lambda h,s,p: clicks.append(p)), patch.object(app,"guard"):
                stop=threading.Event()
                stop.wait=lambda _:False
                app.practice(1,(20,20),(0,0,20,20),{"A":1,"B":2,app.NEXT:3},(),True,2,stop,print,lambda _:None)
        clicks=[]
        run([1,1,2,3,3],clicks)
        self.assertEqual(clicks,[1,2,3,1,2])
        clicks=[]
        with self.assertRaises(ValueError): run([1,2],clicks)
        self.assertEqual(clicks,[])
        with self.assertRaises(ValueError): run([1,1,2,2],clicks)
        self.assertEqual(clicks,[1,2,3])

if __name__=="__main__":
    unittest.main()
