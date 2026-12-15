import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import prepare


class ModelTests(unittest.TestCase):
    def test_resume_and_reuse(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / prepare.NAME
            partial = target.with_suffix(".th.part")
            partial.write_bytes(b"abc")
            response = io.BytesIO(b"def")
            response.status = 206
            response.headers = {"Content-Range": "bytes 3-5/6"}
            with (
                patch.object(prepare, "SIZE", 6),
                patch.object(prepare, "SHA", hashlib.sha256(b"abcdef").hexdigest()),
                patch.object(prepare, "urlopen", return_value=response) as get,
                patch.dict(prepare.os.environ, {"BASSLAB_OFFLINE": ""}),
            ):
                prepare.ensure(target)
                self.assertEqual(get.call_args.args[0].get_header("Range"), "bytes=3-")
                self.assertEqual(target.read_bytes(), b"abcdef")
                prepare.ensure(target)
                self.assertEqual(get.call_count, 1)
