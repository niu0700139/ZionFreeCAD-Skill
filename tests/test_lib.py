# -*- coding: utf-8 -*-
"""Pure-Python unit tests (no FreeCAD needed): python -m unittest discover -s tests"""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts", "lib"))

from evidence import PASS, FAIL, sha256_bytes, sha256_file, write_json, read_json, inventory  # noqa: E402
from job_schema import validate_job  # noqa: E402


class TestEvidence(unittest.TestCase):
    def test_hash_roundtrip(self):
        self.assertEqual(sha256_bytes(b"abc"),
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.bin")
            with open(p, "wb") as f:
                f.write(b"abc")
            self.assertEqual(sha256_file(p), sha256_bytes(b"abc"))

    def test_atomic_json_and_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.json")
            write_json(p, {"x": 1})
            self.assertEqual(read_json(p)["x"], 1)
            os.makedirs(os.path.join(d, "state"))
            write_json(os.path.join(d, "state", "skip.json"), {})
            self.assertEqual(list(inventory(d)), ["a.json"])


class TestJobSchema(unittest.TestCase):
    def setUp(self):
        self.job = read_json(os.path.join(ROOT, "jobs", "bracket_demo.json"))

    def test_valid_job(self):
        self.assertEqual(validate_job(self.job, ROOT), [])

    def test_rejects_bad_units_and_missing_script(self):
        bad = dict(self.job, units="inch", build_script="nope.py")
        errors = validate_job(bad, ROOT)
        self.assertTrue(any("mm" in e for e in errors))
        self.assertTrue(any("build_script" in e for e in errors))

    def test_rejects_absolute_output(self):
        bad = dict(self.job, outputs={"document": "C:/tmp/a.FCStd"})
        self.assertTrue(any("relative" in e for e in validate_job(bad, ROOT)))

    def test_drawing_job_config(self):
        job = read_json(os.path.join(ROOT, "jobs", "bicycle_drawing.json"))
        self.assertEqual(validate_job(job, ROOT), [])
        bad = dict(job, drawing={"sheet": "a5"})
        self.assertTrue(any("sheet" in e for e in validate_job(bad, ROOT)))


if __name__ == "__main__":
    unittest.main()
