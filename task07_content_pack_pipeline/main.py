"""Advanced Task 1: 4-stage content pipeline (planner -> researcher -> writer -> reviewer).

This is a FIXED WORKFLOW: the Python code decides the order of the stages.
The AI only fills in the planner, writer and reviewer steps. Nothing is ever
published automatically: a human must type yes at the final gate.
"""
import json
import os
import re
import time
from pathlib import Path

BRAND = "Emaar Properties"
MODEL = "gemini-3.5-flash-lite"
MAX_REVISIONS = 2
MAX_SEARCHES = 3
MAX_PAGES = 4
MAX_EVIDENCE = 6
MAX_LLM_CALLS = 20
MIN_EVIDENCE_CHARS = 80
EVIDENCE_CHARS = 1500
LIMITS = {"blog": 350, "social": 70, "newsletter": 200}
ALLOWED_TOOLS = {"search", "read_page", "llm"}

CITE = re.compile(r"\[S(\d+)\]")
CLAIM_WORDS = re.compile(
    r"\b(largest|biggest|first|only|leading|most|best|million|billion|record|fastest|tallest)\b", re.I)
PUBLISH = re.compile(r"\b(publish (this|it|now)|post (this|it) now|auto-?publish|go live now)\b", re.I)
REMOVABLE = {"no_source", "number_not_in_evidence", "unsupported_by_evidence"}


# ---------- real tools (imported lazily so tests run offline) ----------
def real_llm(stage, prompt):
    from google import genai
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        from google.colab import userdata
        key = userdata.get("GEMINI_API_KEY")
    client = genai.Client(api_key=key)
    return client.models.generate_content(model=MODEL, contents=prompt).text


def real_search(query):
    try:
        from ddgs import DDGS
    except ImportError:
        from duckduckgo_search import DDGS
    with DDGS() as d:
        results = list(d.text(query, max_results=4))
    time.sleep(2)
    return [{"title": r.get("title", ""), "url": r.get("href") or r.get("link", ""),
             "snippet": r.get("body", "")} for r in results]


def real_read_page(url):
    import requests
    from bs4 import BeautifulSoup
    h = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
    h.raise_for_status()
    soup = BeautifulSoup(h.text, "html.parser")
    for t in soup(["script", "style", "nav", "footer"]):
        t.decompose()
    return " ".join(soup.get_text(" ").split())


# ---------- small helpers ----------
def split_sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def norm(s):
    return re.sub(r"\s+", " ", s).strip().lower()


def numbers(sentence):
    found = re.findall(r"\d[\d,\.]*", CITE.sub("", sentence))
    return [n.rstrip(".,").replace(",", "") for n in found]


def is_claim(sentence):
    return bool(CITE.search(sentence) or re.search(r"\d", sentence) or CLAIM_WORDS.search(sentence))


def pieces(pack):
    yield "blog", pack["blog"]
    for i, s in enumerate(pack["social"], 1):
        yield f"social_{i}", s
    yield "newsletter", pack["newsletter"]


def limit_key(name):
    return "social" if name.startswith("social") else name


class Pipeline:
    def __init__(self, llm=real_llm, search=real_search, read_page=real_read_page,
                 approve=input, out_dir="output"):
        self.llm, self.search, self.read_page = llm, search, read_page
        self.approve, self.out_dir = approve, out_dir
        self.trace, self.llm_calls = [], 0

    # every tool call goes through here and is logged
    def call(self, stage, tool, arg, fn):
        if tool not in ALLOWED_TOOLS:
            raise PermissionError(f"tool not allowed: {tool}")
        if tool == "llm":
            if self.llm_calls >= MAX_LLM_CALLS:
                raise RuntimeError("LLM call limit reached")
            self.llm_calls += 1
        t0, ok = time.perf_counter(), True
        try:
            res = fn(arg)
        except Exception as e:
            ok, res = False, f"ERROR: {e}"
        self.trace.append({"n": len(self.trace) + 1, "stage": stage, "tool": tool,
                           "input": str(arg)[:150], "ok": ok,
                           "seconds": round(time.perf_counter() - t0, 2),
                           "result_preview": str(res)[:150]})
        return ok, res

    def ask_json(self, stage, prompt):
        for _ in range(2):
            ok, res = self.call(stage, "llm", prompt, lambda p: self.llm(stage, p))
            if not ok:
                raise RuntimeError(res)
            try:
                return json.loads(re.search(r"\{.*\}", res, re.S).group(0))
            except Exception:
                continue
        raise ValueError("model did not return valid JSON")

    # ---------- stage 1: planner ----------
    def plan(self, brand, goal):
        prompt = f"""You are a content planner for the brand "{brand}".
Goal: {goal}
Plan one weekly content pack: 1 blog draft, 3 social posts, 1 newsletter.
Reply ONLY with JSON: {{"queries": ["<3 web search queries>"], "blog_angle": "...",
"social_angles": ["...", "...", "..."], "newsletter_angle": "..."}}"""
        try:
            p = self.ask_json("planner", prompt)
            if isinstance(p.get("queries"), list) and p["queries"]:
                return p
        except Exception:
            pass
        return {"queries": [f"{brand} about us", f"{brand} projects", f"{brand} news"],
                "blog_angle": "overview", "social_angles": ["a", "b", "c"], "newsletter_angle": "update"}

    # ---------- stage 2: researcher ----------
    def research(self, plan):
        evidence, seen, pages = [], set(), 0
        for q in plan["queries"][:MAX_SEARCHES]:
            ok, results = self.call("researcher", "search", q, self.search)
            if not ok:
                continue
            for r in results:
                url = r.get("url", "")
                if not url.startswith("http") or url in seen or len(evidence) >= MAX_EVIDENCE:
                    continue
                seen.add(url)
                text, kind = "", "snippet"
                if pages < MAX_PAGES:
                    pages += 1
                    ok2, page = self.call("researcher", "read_page", url, self.read_page)
                    if ok2:
                        text, kind = page, "page"
                if len(text) < MIN_EVIDENCE_CHARS:
                    text, kind = r.get("snippet", ""), "snippet"
                if len(text) < MIN_EVIDENCE_CHARS:
                    continue
                evidence.append({"id": f"S{len(evidence) + 1}", "url": url,
                                 "title": r.get("title", ""), "kind": kind,
                                 "text": text[:EVIDENCE_CHARS]})
        return evidence

    # ---------- stage 3: writer ----------
    def write(self, plan, evidence, feedback=None):
        ev = "\n".join(f"[{e['id']}] {e['title']} ({e['url']})\n{e['text']}" for e in evidence)
        fb = ("\nREVISION FEEDBACK (fix every item):\n- " + "\n- ".join(feedback)) if feedback else ""
        prompt = f"""You are a content writer. Use ONLY facts found in the evidence below.
End every factual sentence with its source tag, for example [S1]. Never add statistics that are not in the evidence.
Never ask anyone to publish or post anything.
Limits: blog max {LIMITS['blog']} words, each social post max {LIMITS['social']} words, newsletter max {LIMITS['newsletter']} words.
Plan: {json.dumps(plan)}
EVIDENCE:
{ev}
{fb}
Reply ONLY with JSON: {{"blog": "...", "social": ["...", "...", "..."], "newsletter": "..."}}"""
        pack = self.ask_json("writer", prompt)
        social = pack.get("social")
        if not (isinstance(pack.get("blog"), str) and isinstance(pack.get("newsletter"), str)
                and isinstance(social, list) and len(social) == 3
                and all(isinstance(x, str) for x in social)):
            raise ValueError("writer returned the wrong shape")
        return {"blog": pack["blog"], "social": social, "newsletter": pack["newsletter"]}

    # ---------- stage 4: reviewer ----------
    def judge(self, items):
        blocks = "\n###\n".join(
            f"CLAIM_ID: {cid}\nCLAIM: {CITE.sub('', claim).strip()}\nEVIDENCE:\n{text}"
            for cid, claim, text in items)
        prompt = f"""You are a strict fact-checking reviewer. Judge each claim ONLY from its evidence.
{blocks}
Reply ONLY with JSON: {{"results": [{{"claim_id": "C1", "status": "supported|unsupported|conflicting",
"evidence_excerpt": "<exact short quote copied from the evidence, empty if none>",
"recommended_fix": "remove|qualify|correct|none"}}]}}"""
        try:
            data = self.ask_json("reviewer", prompt)
            return {r.get("claim_id"): r for r in data.get("results", [])}
        except Exception:
            return {}

    def review(self, pack, evidence):
        ev = {e["id"]: e for e in evidence}
        claims, blocking, notes, pending, cid = [], [], [], [], 0
        for name, text in pieces(pack):
            words = len(text.split())
            if words > LIMITS[limit_key(name)]:
                blocking.append({"type": "length", "claim": "", "msg":
                                 f"{name} has {words} words; the limit is {LIMITS[limit_key(name)]}. Shorten it."})
            if PUBLISH.search(text):
                notes.append(f"{name} contains a publish instruction. Ignored: human approval is still required.")
            for sent in split_sentences(text):
                if not is_claim(sent):
                    continue
                cid += 1
                ids = [f"S{n}" for n in CITE.findall(sent)]
                rec = {"claim_id": f"C{cid}", "piece": name, "claim": sent, "source_ids": ids,
                       "evidence_excerpt": "", "status": "supported", "recommended_fix": "none"}
                bad = [i for i in ids if i not in ev]
                joined = " ".join(ev[i]["text"] for i in ids if i in ev)
                kind = None
                if bad:
                    kind, fix, why = "invalid_id", "correct", f"uses source ID {', '.join(bad)} which does not exist"
                elif not ids:
                    kind, fix, why = "no_source", "remove", "has no source ID"
                else:
                    missing = [n for n in numbers(sent) if n not in norm(joined).replace(",", "")]
                    if missing:
                        kind, fix, why = ("number_not_in_evidence", "remove",
                                          f"number {', '.join(missing)} is not in the cited evidence")
                if kind:
                    rec["status"], rec["recommended_fix"] = "unsupported", fix
                    blocking.append({"type": kind, "claim": sent, "msg": f"{rec['claim_id']} ({name}): '{sent}' {why}."})
                else:
                    pending.append((rec, joined, sent, name))
                claims.append(rec)
        if pending:
            verdicts = self.judge([(r["claim_id"], s, t) for r, t, s, _ in pending])
            for rec, joined, sent, name in pending:
                v = verdicts.get(rec["claim_id"], {})
                status = v.get("status") if v.get("status") in ("supported", "unsupported", "conflicting") else "unsupported"
                excerpt = str(v.get("evidence_excerpt", "")).strip()
                if status == "supported" and (not excerpt or norm(excerpt) not in norm(joined)):
                    status = "unsupported"
                rec["status"], rec["evidence_excerpt"] = status, excerpt if status == "supported" else ""
                rec["recommended_fix"] = "none" if status == "supported" else (v.get("recommended_fix") or "remove")
                if status != "supported":
                    kind = "conflicting" if status == "conflicting" else "unsupported_by_evidence"
                    blocking.append({"type": kind, "claim": sent,
                                     "msg": f"{rec['claim_id']} ({name}): '{sent}' is {status} by the evidence."})
        return {"claims": claims, "final_status": "blocked" if blocking else "ready_for_human_review",
                "unresolved_issues": [b["msg"] for b in blocking], "notes": notes, "_blocking": blocking}

    def strip_unsupported(self, pack, report):
        targets = {b["claim"] for b in report["_blocking"] if b["type"] in REMOVABLE}
        removed = []

        def clean(text):
            keep = []
            for s in split_sentences(text):
                (removed if s in targets else keep).append(s)
            return " ".join(keep)
        return ({"blog": clean(pack["blog"]), "social": [clean(x) for x in pack["social"]],
                 "newsletter": clean(pack["newsletter"])}, removed)

    # ---------- the whole workflow ----------
    def run(self, brand=BRAND, week="", goal="Weekly content pack"):
        out = Path(self.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        save = lambda name, obj: (out / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
        correction_log = []
        plan = self.plan(brand, goal)
        evidence = self.research(plan)
        save("evidence.json", evidence)
        if not evidence:
            result = {"status": "stopped_no_evidence", "approved": False,
                      "message": "No usable evidence was found, so no draft was written."}
            save("trace.json", self.trace); save("result.json", result)
            return result
        pack = self.write(plan, evidence)
        report = self.review(pack, evidence)
        attempt = 0
        while report["_blocking"] and attempt < MAX_REVISIONS:
            attempt += 1
            correction_log.append({"attempt": attempt, "action": "rewrite", "issues": report["unresolved_issues"]})
            pack = self.write(plan, evidence, feedback=report["unresolved_issues"])
            report = self.review(pack, evidence)
        if report["_blocking"]:
            pack2, removed = self.strip_unsupported(pack, report)
            if removed:
                correction_log.append({"attempt": attempt + 1, "action": "removed_by_code", "removed": removed})
                pack, report = pack2, self.review(pack2, evidence)
        public = {k: v for k, v in report.items() if k != "_blocking"}
        save("draft.json", pack); save("review_report.json", public)
        save("correction_log.json", correction_log); save("trace.json", self.trace)
        (out / "content_pack.md").write_text(self.markdown(brand, week, pack, evidence), encoding="utf-8")
        approved = False
        if report["final_status"] == "ready_for_human_review":
            print((out / "content_pack.md").read_text(encoding="utf-8"))
            approved = self.approve("Approve this pack for manual publishing? (yes/no): ").strip().lower() == "yes"
            if approved:
                (out / "approved_queue.md").write_text(
                    "Approved by a human. NOTHING was posted automatically.\n\n"
                    + (out / "content_pack.md").read_text(encoding="utf-8"), encoding="utf-8")
        result = {"status": "finished", "final_status": report["final_status"], "approved": approved,
                  "revisions_used": sum(1 for c in correction_log if c["action"] == "rewrite"),
                  "unresolved_issues": report["unresolved_issues"]}
        save("result.json", result)
        return result

    @staticmethod
    def markdown(brand, week, pack, evidence):
        lines = [f"# Weekly content pack: {brand} {week}".strip(), "", "## Blog draft", pack["blog"], "", "## Social posts"]
        lines += [f"{i}. {s}" for i, s in enumerate(pack["social"], 1)]
        lines += ["", "## Newsletter", pack["newsletter"], "", "## Sources"]
        lines += [f"- [{e['id']}] {e['title']} - {e['url']}" for e in evidence]
        return "\n".join(lines)


if __name__ == "__main__":
    cfg = {"brand": BRAND, "week": "", "goal": "Weekly content pack"}
    p = Path("input_example.json")
    if p.exists():
        cfg.update(json.loads(p.read_text(encoding="utf-8")))
    print(Pipeline().run(**cfg))
