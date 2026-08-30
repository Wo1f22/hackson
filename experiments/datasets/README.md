# Dynamic evaluation datasets

`comparison_v2.jsonl` and `stress_v2.jsonl` are deterministically generated from
the frozen catalog by `scripts/generate_dynamic_sets.py`. Public targets are
excluded and the two generated target sets are disjoint.

- comparison v2: 900 sessions at the official 40/40/15/5 scenario mix;
- stress v2: 400 sessions with 100 sessions in each scenario.

The dataset contains evaluator-only target and scenario fields. The Agent receives
only `user_profile`, the current user message, turn number, and `top_k`. Do not add
code under `shopping_agent/` or `starter/` that reads this directory.

Regenerate exactly with:

```powershell
.\.venv\Scripts\python.exe scripts\generate_dynamic_sets.py
```
