import tempfile
import time
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
import server
from demo import save


class WebTests(unittest.TestCase):
    def test_upload(self):
        self.assertEqual(
            TestClient(server.app).get("/vendor/alphaTab.min.js").status_code, 200
        )
        old = server.root
        with tempfile.TemporaryDirectory() as temp:
            server.root = Path(temp)
            self.addCleanup(setattr, server, "root", old)
            client = TestClient(server.app)
            self.assertEqual(client.post("/jobs").status_code, 403)
            client.headers["X-BassLab"] = "1"
            self.assertEqual(
                client.post("/jobs", data={"url": "http://localhost"}).status_code, 400
            )
            path = server.root / "demo.wav"
            save(path)
            key = client.post(
                "/jobs",
                files={"file": ("demo.wav", path.read_bytes())},
                data={"stem": "true", "bpm": "98"},
            ).json()
            for _ in range(100):
                if key not in server.active:
                    break
                time.sleep(0.1)
            self.assertEqual(client.get("/jobs").json()[0]["status"], "完成")
            url = "/files/" + key + "/"
            result = client.get(url + "done.json").json()
            self.assertEqual(result["bpm"], 98)
            self.assertEqual(len(result["events"]), 8)
            for n in "45":
                self.assertIn(
                    b"GUITAR PRO", client.get(url + "bass" + n + ".gp5").content
                )
            self.assertEqual(
                client.get(
                    url + "original.wav", headers={"Range": "bytes=0-9"}
                ).status_code,
                206,
            )

            self.assertEqual(client.get("/health").status_code, 200)
            duplicate = client.post(
                "/jobs", files={"file": ("copy.wav", path.read_bytes())}
            )
            self.assertEqual(duplicate.status_code, 409)
            endpoint = "/manage/" + key
            client.post(endpoint, data={"action": "rename", "name": "歌手 - 曲 - 版本"})
            self.assertEqual(client.get("/jobs").json()[0]["name"], "歌手 - 曲 - 版本")
            self.assertIn(
                "filename", client.get(url + "bass4.gp5").headers["content-disposition"]
            )
            retry = client.post(
                endpoint, data={"action": "retry", "detailed": "true"}
            ).json()
            server.worker.submit(lambda: None).result(timeout=10)
            self.assertEqual(
                client.get("/files/" + retry + "/done.json").status_code, 200
            )
            self.assertEqual(
                client.post(endpoint, data={"action": "remove"}).status_code, 200
            )
            self.assertEqual(client.get(url + "done.json").status_code, 404)

    def test_metadata(self):
        from unittest.mock import patch
        import httpx

        sample = {
            "title": "<em>Over</em>",
            "author": "歌手",
            "pic": "//example.org/p.png",
            "duration": "05:19",
            "bvid": "BV1234567890",
        }
        r = httpx.Response(
            200,
            request=httpx.Request("GET", "https://example.org"),
            json={"code": 0, "data": {"result": [sample]}},
        )
        with patch("server.httpx.get", return_value=r):
            result = server.search("bili", "Over")[0]
            self.assertEqual((result["duration"], result["name"]), (319, "Over"))
        self.assertEqual(server.label("歌手 - 歌曲 - 版本"), "歌手 - 歌曲 - 版本")
