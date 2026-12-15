import tempfile
import time
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
import server
from demo import save


class WebTests(unittest.TestCase):
    def test_upload(self):
        old = server.root
        with tempfile.TemporaryDirectory() as temp:
            server.root = Path(temp)
            self.addCleanup(setattr, server, "root", old)
            client = TestClient(server.app)
            self.assertEqual(client.post("/jobs").status_code, 403)
            client.headers["X-BassLab"] = "1"
            self.assertEqual(client.post("/jobs", data={"url": "http://localhost"}).status_code, 400)
            path = server.root/"demo.wav"
            save(path)
            key = client.post("/jobs", files={"file": ("demo.wav", path.read_bytes())},
                              data={"stem": "true", "bpm": "98"}).json()
            for _ in range(100):
                if key not in server.active:
                    break
                time.sleep(.1)
            self.assertEqual(client.get("/jobs").json()[0]["status"], "完成")
            url = "/files/" + key + "/"
            result = client.get(url+"done.json").json()
            self.assertEqual(result["bpm"], 98)
            self.assertEqual(len(result["events"]), 8)
            for n in "45":
                self.assertIn(b"GUITAR PRO", client.get(url+"bass"+n+".gp5").content)
            self.assertEqual(client.get(url+"original.wav", headers={"Range":"bytes=0-9"}).status_code, 206)
