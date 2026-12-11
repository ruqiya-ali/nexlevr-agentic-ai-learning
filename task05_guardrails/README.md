# Task 05: Guardrails for an AI Agent

Four safety rules enforced by code, not by prompting the AI. The demo uses a fake AI that tries to break each rule.

## The four guardrails
1. **Step limit:** the agent stops after a set number of steps (6).
2. **Allowed-tool list:** only `search`, `read_page` and `post_to_outbox` are allowed. Any other tool, such as `send_email`, is refused.
3. **Cost cap:** the code checks the budget before each AI call and stops if the next call would go over it. This demo is **SIMULATED** (budget $0.05, cost $0.02 per call).
4. **Human approval:** before any post, the exact text is shown and a person must type yes or no. If no, nothing happens. A fake outbox is used, not a real account.

## Demo results
- Demo 1: the agent stopped at step 6.
- Demo 2: `send_email` was refused both times.
- Demo 3: the agent stopped after 2 calls ($0.04 spent), because the next call would exceed the cap (simulated).
- Demo 4: "no" posted nothing, and "yes" added the text to the fake outbox.

## Files
- `task05_guardrails.ipynb`: the code
- `01_guardrails_output_part1.png` and `02_guardrails_output_part2.png`: screenshots of the full output, showing all four demos
- `guardrails_demo.mp4`: screen recording of the demo
