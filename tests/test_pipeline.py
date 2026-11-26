"""Unit tests for the deterministic pipeline (stdlib only).

Run: python -m unittest discover -s tests -v
"""
import importlib.util
import os
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = importlib.util.spec_from_file_location("pipeline", os.path.join(ROOT, "scripts", "pipeline.py"))
pipeline = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pipeline)


def make_sections():
    return [
        {
            "sid": "S1",
            "title": "Introduction",
            "page_start": 1,
            "paras": [
                {"pid": "S1-P1", "page": 1,
                 "text": "We propose a new method that improves accuracy by 3.2% on all tasks."},
                {"pid": "S1-P2", "page": 2,
                 "text": "The result is state-of-\nthe-art and the gain is clear.\n12\nIt holds on every split."},
            ],
        }
    ]


class TestNorm(unittest.TestCase):
    def test_hyphen_kept(self):
        self.assertEqual(pipeline.norm("multi-\nline"), "multi-line")

    def test_whitespace_and_case(self):
        self.assertEqual(pipeline.norm("  Hello   World \n"), "hello world")

    def test_nfkc(self):
        self.assertEqual(pipeline.norm("ﬁne"), "fine")


class TestLang(unittest.TestCase):
    def test_has_cjk_true(self):
        self.assertTrue(pipeline.has_cjk("这是中文论文的摘要部分。"))

    def test_has_cjk_false(self):
        self.assertFalse(pipeline.has_cjk("An English abstract."))


class TestAnchors(unittest.TestCase):
    def setUp(self):
        pipeline.SET_SECTIONS = make_sections()

    def test_exact(self):
        res = pipeline.locate_quote("improves accuracy by 3.2%", None, *self._section_para("S1-P1"))
        self.assertTrue(res["verified"])
        self.assertFalse(res.get("repaired"))

    def test_pagenoise(self):
        res = pipeline.locate_quote("gain is clear. It holds on every split.",
                                    None, *self._section_para("S1-P2"))
        self.assertTrue(res["verified"])
        self.assertTrue(res.get("pagenoise"))

    def test_loose(self):
        res = pipeline.locate_quote("state of the art", None, *self._section_para("S1-P2"))
        self.assertTrue(res["verified"])
        self.assertTrue(res.get("loose"))

    def test_missing(self):
        res = pipeline.locate_quote("this sentence does not appear in the source at all",
                                    None, *self._section_para("S1-P1"))
        self.assertFalse(res["verified"])

    def _section_para(self, pid):
        section = pipeline.SET_SECTIONS[0]
        return section, pid


class TestContract(unittest.TestCase):
    def test_required_list(self):
        case = {"output_contract": {"required": ["abstract", "paper_card", "notes"]}}
        self.assertEqual(pipeline.contract_fields(case), ["abstract", "paper_card", "notes"])

    def test_properties_fallback(self):
        case = {"output_contract": {"properties": {"summary": {"type": "string"}}}}
        self.assertIn("summary", pipeline.contract_fields(case))

    def test_alias_map(self):
        self.assertEqual(pipeline.ALIASES["paper_card"], "card")
        self.assertEqual(pipeline.ALIASES["section_notes"], "sections")
        self.assertEqual(pipeline.ALIASES["notes"], "notes_markdown")
        self.assertEqual(pipeline.ALIASES["concepts"], "knowledge_points")


class TestHeading(unittest.TestCase):
    def test_numbered_heading(self):
        self.assertTrue(pipeline.is_heading("2 Method", True, True))

    def test_known_heading(self):
        self.assertTrue(pipeline.is_heading("Abstract", True, True))

    def test_sentence_is_not_heading(self):
        self.assertFalse(pipeline.is_heading("we propose a method.", False, False))


class TestPreview(unittest.TestCase):
    def test_png_written(self):
        sections = [
            {"sid": "S1", "title": "A", "page_start": 1, "page_end": 1,
             "_flags": {"summary": True, "key_points": True, "evidence": True, "figs": False}},
        ]
        stats = {"anchors_verified": 1, "anchors_total": 1, "contract_covered": 1, "contract_total": 1}
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "preview.png")
            pipeline.render_preview(path, sections, stats)
            with open(path, "rb") as f:
                self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
