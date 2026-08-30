# Shopping Copilot Agent Harness

## Objective

The harness is optimized for the competition objective rather than unrestricted
chat. Every turn must increase the probability that the hidden target appears as
early and as high as possible in the Top 10:

```text
TechnicalScore = 0.50 * HitRate@10 + 0.30 * MRR + 0.20 * Efficiency
```

The system therefore recommends products on every turn, asks at most one
machine-readable clarification question, and uses deterministic fallbacks whenever
an LLM or external service is unavailable.

## Control graph

```mermaid
flowchart LR
    S((START)) -->|reset| I[Initialize checkpoint]
    I --> E((END))
    S -->|turn| U[Understand intent]
    U --> M[Update event memory]
    M --> R[Multi-route retrieval]
    R --> Q[Value-of-Information planner]
    Q --> C[Compose question + Top 10]
    C --> E
```

LangGraph's `InMemorySaver` checkpoints state by the official `session_id`. The
same schema can later use a SQLite or Postgres checkpointer without changing the
competition adapter.

## State contract

Important state channels are:

- `history`: user and assistant turns.
- `intent_history`: Buying, Browsing, Override, Boundary, and confidence by turn.
- `active_constraints`: current must/prefer/dislike events.
- `superseded_constraints`: append-only audit trail for changed intent.
- `no_preference`: attributes the user explicitly declined to constrain.
- `asked_attributes`: prevents repetitive questions.
- `user_portrait`: compact profile generated from the anonymized prior and active preferences.
- `candidate_ids` and `candidate_scores`: latest retrieval result.
- `question_utilities`: transparent explanation of why the next attribute was asked.

## Two-speed intent intelligence

The rule layer handles explicit competition language with zero token cost:

- Buying versus Browsing routing.
- Color, material, budget, category, and basic brand extraction.
- `must`, `prefer`, and `dislike` polarity.
- Intent-override markers and boundary/no-preference messages.

When `SHOPPING_LLM_MODE=auto`, a provider-native structured-output LLM is called
only below the confidence threshold. Its result must validate against the
`IntentDecision` Pydantic schema. Provider failures fall back to the rule decision
instead of causing an evaluator miss.

## Event-sourced memory

Constraints are not stored as one mutable query string. Each constraint records
its attribute, value, polarity, confidence, evidence, source turn, and category
scope. When an override is detected, only attributes replaced by the latest
message move to `superseded_constraints`; unrelated constraints remain active.
The search is rebuilt only from active events. This prevents old preferences from
contaminating the new intent and provides an inspectable explanation for the demo.

## Multi-route retrieval

The catalog is indexed in SQLite FTS5 with field weights favoring title and
category. Each turn runs complementary routes:

1. Latest-message retrieval.
2. Accumulated active-constraint retrieval.
3. Category plus latest-message retrieval.
4. Weak profile-prior retrieval for Browsing sessions.
5. A high-recall OR route and high-precision AND route per query.

Routes are combined with Reciprocal Rank Fusion. The fused candidates are reranked
using title/category overlap, hard and soft constraint coverage, negative-constraint
penalties, budget compatibility, and only a tiny rating-quality prior. Global
popularity is disabled in selected B2; experimental B4 applies
`log1p(rating_number)` only inside narrow semantic-score tie groups. Recommendation
scores are internal; the official output contains catalog `parent_asin` values only.

## Value-of-Information question policy

For each not-yet-asked attribute, the selected B2 policy estimates:

```text
utility(attribute) = candidate_coverage
                   * split_quality
                   * cardinality_penalty
                   * answerability
                   * remaining_turn_urgency
```

The policy asks the attribute with the highest expected candidate-space reduction
only when its utility exceeds the approximately 0.02 score cost of another round;
there is no fixed material-first rule. The staged `1/1/1/2/4/10` shortlist expands
immediately to Top 10 on hard-constraint conflict, route Top-1 disagreement, a
repeated unproductive Top-1, or an explicit no-more-preference response. Additional
override/category-switch exits are retained behind the B3 ablation switch.

## Competition adapter

`starter/agent.py` remains deliberately small and preserves the required API:

```python
class Agent:
    def reset(self, session_id: str, user_profile: dict) -> None: ...
    def respond(self, session_id: str, user_message: str, turn: int, top_k: int) -> dict: ...
```

No organizer labels, target IDs, review text, or private information are read by
the harness.

## Configuration

```text
SHOPPING_LLM_MODE=off|auto|always
SHOPPING_LLM_MODEL=<model available to the team>
SHOPPING_LLM_THRESHOLD=0.68
SHOPPING_ABLATION=B0|B1|B2|B3|B4
OPENAI_API_KEY=<environment secret>
```

The default ablation is B2 and works offline. Do not commit `.env` or API keys.

## Validation results

On the released 200-session public evaluator with LLM calls disabled:

| Version | HitRate@10 | MRR | MTTC | TechnicalScore |
|---|---:|---:|---:|---:|
| Official weak BM25 | 0.1250 | 0.0680 | 9.81 | 0.1067 |
| Agent Harness | 0.9400 | 0.5393 | 3.425 | 0.7833 |

Public-set results are development evidence, not a guarantee of private-set
performance. Avoid tuning against individual public target IDs.

## Reproduction

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -v
$env:SHOPPING_LLM_MODE='off'
.\.venv\Scripts\python.exe -m evaluator.local_evaluator --output results.json
.\.venv\Scripts\python.exe -m scripts.demo_agent
```
