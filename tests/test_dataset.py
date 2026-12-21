from copy import deepcopy
import unittest

from scripts.prepare_data import DATA, build, SIZES, CASES
from scripts.validate_data import audit
from src.retrieval.dataset import public_input


class ProjectionTest(unittest.TestCase):
    def test_blind_input(self):
        row = dict(question="Q", language="bn", answers=["A"], exclude=["a"],
                   inject=[dict(id="b", text="B", language="en", private=True)])
        query, docs = public_input(row, [dict(id="a", text="A", language="en")])
        self.assertEqual(query, {"question": "Q", "language": "bn"})
        self.assertEqual(docs, [dict(id="b", text="B", language="en")])


@unittest.skipUnless((DATA / "raw/unions.json").exists(), "download data for integration tests")
class DataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs, _, cls.qs = build()

    def test_reproducible(self):
        docs, _, qs = build()
        self.assertEqual(self.docs, docs)
        self.assertEqual(self.qs, qs)
        self.assertEqual(len(qs), sum(SIZES.values()))
        audit(qs, docs)

    def test_leakage(self):
        q = self.qs[0]
        r = deepcopy(next(x for x in self.qs if x["district_id"] == q["district_id"] and x != q))
        r["split"] = "dev" if q["split"] == "test" else "test"
        with self.assertRaisesRegex(ValueError, "split leakage"):
            audit([q, r], self.docs)

    def test_broken_gold(self):
        q = deepcopy(next(x for x in self.qs if x["task"] == "cross_multi"))
        q["reference_chain"].reverse()
        with self.assertRaisesRegex(ValueError, "chain"):
            audit([q], self.docs)

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit([self.qs[0]] * 2, self.docs)

    def test_wrong_answer(self):
        q = dict(self.qs[0], answers=["invalid"])
        with self.assertRaisesRegex(ValueError, "answer"):
            audit([q], self.docs)

    def test_interventions(self):
        for case in CASES:
            q = next(x for x in self.qs if x["case"] == case)
            _, docs = public_input(q, self.docs)
            texts = {d["id"]: d["text"] for d in docs}
            a, b = q["reference_chain"]
            self.assertEqual(a in texts, case != "broken")
            self.assertEqual(b in texts, case != "missing")
            if q["inject"]:
                subject = texts[b].split(" Upazila is in ")[0]
                matches = [t for t in texts.values() if t.startswith(subject+" Upazila is in ")]
                self.assertEqual(len(matches), 2 if case == "conflict" else 1)
            self.assertEqual(q["answerable"], case == "similar")

    def test_mask_required(self):
        q = dict(next(x for x in self.qs if x["case"] == "missing"), exclude=[])
        with self.assertRaisesRegex(ValueError, "mask"):
            audit([q], self.docs)
