import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "fixtures"


class ReviewCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.report = Path(temp.name) / "report.json"
        self.batch = Path(temp.name) / "batch.json"

    def invoke(self, name, status, action="record"):
        source = FIX / (name + ".json") if name else self.batch
        result = subprocess.run(
            [sys.executable, "-B", "-m", "scoring", action, source, self.report],
            cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)
        if status == 2:
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr.startswith("error: "), result.stderr)
            return result.stderr
        self.assertEqual(result.stderr, "")
        return result.stdout

    def saved(self):
        return json.loads(self.report.read_text())

    def test_mixed_and_provenance(self):
        self.assertEqual(self.invoke("mixed", 1),
                         "T01 100 pass\nT03 85 hold\nT02 request missing input\n"
                         "T04 request missing input\nrouter-17 hold | scored=2 held=1 missing=2\n")
        data = self.saved()
        self.assertEqual(data["records"][1]["reasons"], ["privacy review"])
        self.assertEqual(data["requests"][0], dict(id="T02", input_present=False,
                         decision="block", next="request missing input"))
        self.assertNotIn("DEMO-42", self.report.read_text())
        for key, path in [("batch", FIX/"mixed.json"), ("policy", ROOT/"policy.json"),
                          ("rubric", ROOT/"rubric.json")]:
            self.assertEqual(data["sources"][key]["sha256"],
                             hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(self.invoke("mixed", 0, "verify"), "verified router-17\n")

    def test_threshold_inclusive(self):
        self.invoke("revised", 0)
        row = self.saved()["records"][-1]
        self.assertEqual(row["score"], 80)
        self.assertEqual(row["status"], "pass")
        self.assertTrue(row["input_present"])

    def test_all_missing(self):
        self.invoke("missing", 1)
        self.assertEqual(self.saved()["records"], [])
        self.assertEqual(len(self.saved()["requests"]), 6)
        for request in self.saved()["requests"]:
            self.assertNotIn("score", request)

    def test_low_and_combined_reasons(self):
        self.invoke("low", 1)
        first, second = self.saved()["records"]
        self.assertEqual(first["reasons"], ["below threshold"])
        self.assertEqual(second["reasons"], ["below threshold", "privacy review"])

    def test_bad_batch_leaves_no_output(self):
        for name, msg in [("duplicate", "duplicate case D1"), ("invalid", "I2: accuracy")]:
            self.assertIn(msg, self.invoke(name, 2))
            self.assertFalse(self.report.exists())

    def test_invalid_sources(self):
        for raw in [b'{"cases":[],"cases":[]}', b'{"cases":NaN}', b'[]', b'{', b'\xff',
                    b'{"change":"r","reviewer":"q","cases":[]}']:
            with self.subTest(raw=raw):
                self.batch.write_bytes(raw)
                self.invoke(None, 2)
                self.assertFalse(self.report.exists())

    def test_no_overwrite(self):
        self.invoke("mixed", 1)
        before = self.report.read_bytes()
        self.assertIn("already exists", self.invoke("revised", 2))
        self.assertEqual(self.report.read_bytes(), before)

    def test_replay_detects_changed_source_and_score(self):
        self.batch.write_bytes((FIX/"mixed.json").read_bytes())
        self.invoke(None, 1)
        data = self.saved()
        self.batch.write_bytes(self.batch.read_bytes() + b" ")
        self.assertIn("differs", self.invoke(None, 2, "verify"))
        self.batch.write_bytes((FIX/"mixed.json").read_bytes())
        data["records"][0]["score"] = 99
        self.report.write_text(json.dumps(data))
        self.assertIn("differs", self.invoke(None, 2, "verify"))

    def test_input_gate_precedes_ratings(self):
        case = {"id": "C", "input": "", "ratings": "pending"}
        batch = dict(change="r", reviewer="q", cases=[case])
        self.batch.write_text(json.dumps(batch))
        self.invoke(None, 1)
        self.assertEqual(self.saved()["records"], [])
        self.report.unlink()
        case["input"] = " 0 "
        self.batch.write_text(json.dumps(batch))
        self.assertIn("expected accuracy", self.invoke(None, 2))
