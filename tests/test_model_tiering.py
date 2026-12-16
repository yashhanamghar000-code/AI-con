"""Tiering must come from the target-cycle model prediction, never from historical cutoffs."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    sys.path.insert(0, str(p))

from scripts.cutoff_forecaster import get_forecaster  # noqa: E402


class ModelTiering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = get_forecaster()

    def test_prediction_has_metadata(self):
        p = self.f.predict("06271", "Computer Engineering", "GOPENS")
        self.assertEqual(p["status"], "ok")
        for k in ("predicted_cutoff", "model_version", "training_period", "label"):
            self.assertTrue(p.get(k) is not None, k)
        self.assertIn("Not an Official CAP Cutoff", p["label"])

    def test_classification_uses_prediction(self):
        p = self.f.predict("06271", "Computer Engineering", "GOPENS")
        pc = p["predicted_cutoff"]
        self.assertEqual(self.f.classify(pc - 5, p)["tier"], "reach")
        self.assertEqual(self.f.classify(pc, p)["tier"], "match")
        self.assertEqual(self.f.classify(pc + 5, p)["tier"], "safe")
        self.assertAlmostEqual(self.f.classify(pc + 1, p)["difference"], 1.0, places=1)

    def test_unknown_segment_abstains_without_fallback(self):
        p = self.f.predict("99999", "Computer Engineering", "GOPENS")
        self.assertEqual(p["status"], "unavailable")
        c = self.f.classify(90.0, p)
        self.assertEqual(c["tier"], "unavailable")
        self.assertIsNone(c["difference"])
        self.assertTrue(p["reason"])

    def test_missing_percentile_is_unavailable(self):
        p = self.f.predict("06271", "Computer Engineering", "GOPENS")
        self.assertEqual(self.f.classify(None, p)["tier"], "unavailable")



class DotenvLoader(unittest.TestCase):
    def test_inline_comments_stripped_and_quotes_kept(self):
        import os
        import tempfile
        from admiro_backend.config.settings import _load_dotenv
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / ".env"
            f.write_text('ZZ_A=development          # note\nZZ_B=\nZZ_C=   # only comment\nZZ_D="a # b"\nZZ_E=x#y\n', encoding="utf-8")
            for k in ("ZZ_A", "ZZ_B", "ZZ_C", "ZZ_D", "ZZ_E"):
                os.environ.pop(k, None)
            _load_dotenv(f)
            self.assertEqual((os.environ["ZZ_A"], os.environ["ZZ_B"], os.environ["ZZ_C"]), ("development", "", ""))
            self.assertEqual((os.environ["ZZ_D"], os.environ["ZZ_E"]), ("a # b", "x#y"))
            for k in ("ZZ_A", "ZZ_B", "ZZ_C", "ZZ_D", "ZZ_E"):
                os.environ.pop(k, None)


if __name__ == "__main__":
    unittest.main()
