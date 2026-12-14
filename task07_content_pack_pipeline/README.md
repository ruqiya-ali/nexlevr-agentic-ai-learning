# Advanced Task 1: Weekly Content Pack Pipeline

A 4-stage Python pipeline (planner, researcher, writer, reviewer) that produces a weekly content pack for Emaar Properties: 1 blog draft, 3 social posts and 1 newsletter.

## Architecture
This is a fixed workflow, not a model-directed agent. The Python code decides the order of the stages. The AI (Gemini, gemini-3.5-flash-lite) only fills in the planner, writer and reviewer steps.
1. Planner: plans the pack and 3 search queries.
2. Researcher: searches the web and reads pages. Each result is saved as an evidence record (S1, S2...) with its URL and text.
3. Writer: drafts the pack using only the evidence and tags each fact with a source ID.
4. Reviewer: checks every factual claim against the saved evidence and writes a report (claim_id, claim, source_ids, evidence_excerpt, status, recommended_fix, final_status, unresolved_issues).

## Guardrails enforced in code
- Every tool call (search, page read, AI call) is logged in trace.json. Tools outside the allowed list are refused.
- A source ID that does not exist blocks the pack.
- A fact with no source, or a number that is not in the cited evidence, is flagged.
- The reviewer must quote the evidence, and the code checks the quote exists in the source text.
- Length limits: blog 350 words, social post 70, newsletter 200.
- At most 2 rewrites. After that, unsupported sentences are removed by code.
- If no usable evidence is found, the run stops and nothing is written.
- Nothing is published automatically. A human must type yes, and even then the pack is only saved to approved_queue.md.

## Limits
- The reviewer is a second AI call. It is not a guarantee of truth, so a human must still read the pack.
- Checking that a URL loads is different from checking that it supports a claim. Only the claim check does the second.
- Evidence is limited to the first 1,500 characters of each page, and search quality depends on DuckDuckGo.

## Files
- main.py, requirements.txt, input_example.json
- tests.py: 8 offline tests with a fake AI and fake search
- Sample run output: evidence.json, draft.json, review_report.json, correction_log.json, trace.json, content_pack.md
