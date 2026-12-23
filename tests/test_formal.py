import csv
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from experiments.analysis import paired, review, review_summary
from experiments.formal import recover
from experiments.report import report


class FormalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_recover(self):
        log = self.folder/"predictions.jsonl"
        line = b'{"id":"a","method":"M2"}\n'
        log.write_bytes(line+b'{"id":')
        self.assertEqual(recover(log),{("a","M2")})
        self.assertEqual(log.read_bytes(),line)
        log.write_bytes(line*2)
        with self.assertRaises(ValueError):
            recover(log)

    def test_paired(self):
        questions = {str(i):dict(district_id=i//2) for i in range(4)}
        rows = [dict(id=i,method=m,metrics=dict(em=int(m=="M3")))
                for i in questions for m in ("M3","M2")]
        value = paired(rows,questions,"em","M3","M2",100)
        self.assertEqual(value["districts"],2)
        self.assertEqual(value["district_bootstrap_95"],[1,1])

    def test_report(self):
        from src.retrieval.dataset import DATA,read
        q = read(DATA/"processed/dev.jsonl")[0]
        spec = dict(split="dev",limit=1,methods={"M1":{}},backend="fixture")
        (self.folder/"manifest.json").write_text(json.dumps(dict(spec=spec)))
        row = dict(id=q["id"],method="M1",task="a",case="normal",metrics=dict(coverage=1,em=1),
                   result=dict(answer="Example",evidence=[],citations=[]))
        (self.folder/"predictions.jsonl").write_text(json.dumps(row)+"\n")
        (self.folder/"complete").write_text("1")
        report(self.folder)
        ET.parse(self.folder/"em.svg")
        with self.assertRaises(ValueError):
            review_summary(self.folder)
        sheet = self.folder/"review.csv"
        with sheet.open(encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
        self.assertNotIn("M1",rows[1])
        rows[1][-3:] = ["0","reference","matches"]
        with sheet.open("w") as out:
            csv.writer(out).writerows(rows)
        report(self.folder)
        review_summary(self.folder)
        self.assertEqual(json.loads((self.folder/"human.json").read_text())["M1"]["rate"],0)
