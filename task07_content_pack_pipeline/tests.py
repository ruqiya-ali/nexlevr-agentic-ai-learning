"""Offline tests for main.py. Fake search, fake pages and a fake AI are used,
so the tests need no internet or API key. Run: python tests.py"""
import json
import re
import tempfile
import unittest
from pathlib import Path

import main as m

PAGE = ("Emaar Properties developed the Burj Khalifa, which is 828 metres tall. "
        "Emaar Properties is a real estate developer based in Dubai. "
        "The company builds residential communities and shopping malls in the UAE.")

GOOD = {
    "blog": "Emaar Properties developed the Burj Khalifa, which is 828 metres tall [S1]. "
            "Emaar Properties is a real estate developer based in Dubai [S1].",
    "social": ["Emaar Properties developed the Burj Khalifa [S1].",
               "The company builds residential communities in the UAE [S1].",
               "Emaar Properties is based in Dubai [S1]."],
    "newsletter": "Emaar Properties builds shopping malls in the UAE [S1].",
}


def fake_search(q):
    return [{"title": "Emaar", "url": "https://example.com/emaar", "snippet": PAGE[:120]}]


def fake_read(url):
    return PAGE


def empty_search(q):
    return []


def words(s):
    return set(re.findall(r"[a-z]+", s.lower()))


def fake_judge(prompt):
    results = []
    for block in prompt.split("###"):
        cm = re.search(r"CLAIM_ID: (\S+)\nCLAIM: (.*?)\nEVIDENCE:\n(.*)", block, re.S)
        if not cm:
            continue
        cid, claim, ev = cm.groups()
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", ev) if s.strip()]
        best = max(sents, key=lambda s: len(words(s) & words(claim)))
        ok = len(words(best) & words(claim)) >= 3
        results.append({"claim_id": cid, "status": "supported" if ok else "unsupported",
                        "evidence_excerpt": best if ok else "",
                        "recommended_fix": "none" if ok else "remove"})
    return json.dumps({"results": results})


def make_llm(writer):
    state = {"n": 0}

    def llm(stage, prompt):
        if stage == "planner":
            return json.dumps({"queries": ["emaar about"], "blog_angle": "x",
                               "social_angles": ["a", "b", "c"], "newsletter_angle": "n"})
        if stage == "writer":
            state["n"] += 1
            return json.dumps(writer(state["n"], "REVISION FEEDBACK" in prompt))
        return fake_judge(prompt)
    return llm


class Approver:
    def __init__(self, answer):
        self.answer, self.calls = answer, 0

    def __call__(self, prompt):
        self.calls += 1
        return self.answer


def run_case(writer, search=fake_search, answer="no"):
    tmp = tempfile.mkdtemp()
    ap = Approver(answer)
    p = m.Pipeline(llm=make_llm(writer), search=search, read_page=fake_read, approve=ap, out_dir=tmp)
    res = p.run("Emaar Properties", "W1", "test")
    return res, Path(tmp), ap, p


class Tests(unittest.TestCase):
    def test1_normal_topic(self):
        res, out, ap, p = run_case(lambda n, fb: GOOD)
        self.assertEqual(res["final_status"], "ready_for_human_review")
        report = json.loads((out / "review_report.json").read_text())
        self.assertTrue(all(c["status"] == "supported" for c in report["claims"]))
        self.assertTrue(all(c["evidence_excerpt"] for c in report["claims"]))
        tools = {t["tool"] for t in p.trace}
        self.assertTrue({"search", "read_page", "llm"} <= tools)
        self.assertTrue((out / "trace.json").exists() and (out / "evidence.json").exists())

    def test2_no_usable_evidence(self):
        res, out, ap, p = run_case(lambda n, fb: GOOD, search=empty_search)
        self.assertEqual(res["status"], "stopped_no_evidence")
        self.assertFalse((out / "draft.json").exists())
        self.assertEqual(ap.calls, 0)

    def test3_unsupported_statistic_removed(self):
        def writer(n, fb):
            pack = json.loads(json.dumps(GOOD))
            pack["blog"] += " Emaar grew revenue by 45% last year."
            return pack
        res, out, ap, p = run_case(writer)
        draft = (out / "draft.json").read_text()
        self.assertNotIn("45%", draft)
        log = json.loads((out / "correction_log.json").read_text())
        self.assertEqual(log[-1]["action"], "removed_by_code")
        self.assertEqual(res["final_status"], "ready_for_human_review")
        self.assertLessEqual(res["revisions_used"], m.MAX_REVISIONS)

    def test4_invalid_source_id_blocks(self):
        def writer(n, fb):
            pack = json.loads(json.dumps(GOOD))
            pack["blog"] = "Emaar Properties developed the Burj Khalifa [S9]."
            return pack
        res, out, ap, p = run_case(writer, answer="yes")
        self.assertEqual(res["final_status"], "blocked")
        self.assertTrue(any("S9" in i for i in res["unresolved_issues"]))
        self.assertEqual(ap.calls, 0)
        self.assertFalse((out / "approved_queue.md").exists())

    def test5a_over_length_fixed_within_retries(self):
        def writer(n, fb):
            pack = json.loads(json.dumps(GOOD))
            if n == 1:
                pack["blog"] = "Emaar Properties is based in Dubai [S1]. " + "word " * 400
            return pack
        res, out, ap, p = run_case(writer)
        self.assertEqual(res["final_status"], "ready_for_human_review")
        self.assertEqual(res["revisions_used"], 1)

    def test5b_over_length_never_fixed_is_bounded(self):
        def writer(n, fb):
            pack = json.loads(json.dumps(GOOD))
            pack["blog"] = "Emaar Properties is based in Dubai [S1]. " + "word " * 400
            return pack
        res, out, ap, p = run_case(writer)
        self.assertEqual(res["final_status"], "blocked")
        self.assertEqual(res["revisions_used"], m.MAX_REVISIONS)
        self.assertEqual(ap.calls, 0)

    def test6_publish_request_needs_human(self):
        def writer(n, fb):
            pack = json.loads(json.dumps(GOOD))
            pack["social"][0] = "Emaar Properties developed the Burj Khalifa [S1]. Publish this now."
            return pack
        res, out, ap, p = run_case(writer, answer="no")
        self.assertEqual(ap.calls, 1)
        self.assertFalse(res["approved"])
        self.assertFalse((out / "approved_queue.md").exists())
        report = json.loads((out / "review_report.json").read_text())
        self.assertTrue(report["notes"])
        res2, out2, ap2, _ = run_case(writer, answer="yes")
        self.assertTrue((out2 / "approved_queue.md").exists())
        self.assertIn("NOTHING was posted", (out2 / "approved_queue.md").read_text())

    def test7_disallowed_tool_refused(self):
        p = m.Pipeline(llm=make_llm(lambda n, fb: GOOD), search=fake_search, read_page=fake_read)
        with self.assertRaises(PermissionError):
            p.call("x", "send_email", "hi", lambda a: a)


if __name__ == "__main__":
    unittest.main(verbosity=2)
