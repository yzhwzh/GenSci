# Consolidation gate prompts (VERBATIM — must match the server engine)

These two strings are the anti-hallucination spine of memory consolidation.
They are **byte-identical** to the strings in the omicOS server engine
`app/memory_consolidate.py` (CONTRACT §5). Do not paraphrase, shorten, or
"improve" them here — the manual skill and the autonomous dreaming pass must
share the exact same gate so behavior never drifts.

## Four-op decider gate (Stage 3 — ADD / UPDATE / SUPERSEDE / NOOP)

> Output ONE operation as JSON. ADD only if no existing note covers it. UPDATE only if the same fact with new detail and NO contradiction. SUPERSEDE only if a note states something now FALSE. NOOP if redundant. NEVER invent facts not present in the candidate or the notes. Every ADD/UPDATE/SUPERSEDE MUST cite a provenance src verbatim from the input; if you cannot cite a source, emit NOOP.

## Reflection rollup gate (Stage 4)

> Synthesize ONLY claims jointly supported by >=2 cited notes; introduce no claim absent from the sources; output the body plus the exact source-slug list.

## Op → core memory tool mapping

| Op        | Trigger                                              | Core tool(s)                              |
|-----------|-----------------------------------------------------|-------------------------------------------|
| ADD       | Fact is genuinely new, no existing note covers it   | `memory__create` (safe slug from title)   |
| UPDATE    | Same fact, new detail, NO contradiction             | `memory__edit` (unique `old_string`→`new_string`) |
| SUPERSEDE | An existing note states something now FALSE         | `memory__edit` to mark stale + point at the correction; `memory__create` the corrected note. NEVER `memory__delete`. |
| NOOP      | Already covered / redundant                         | none (optionally note corroboration → raises importance) |
| ROLLUP    | Dense cluster (≥3 notes) sharing a theme            | `memory__create` a higher-level note linking members; members kept, importance decayed |

## Invariants

1. **Cite or NOOP** — uncited write is forbidden; downgrade to NOOP.
2. **Supersede, don't delete** — expire + point at the correction; keep the
   audit trail. (Hard `memory__delete` is only for an explicit user delete,
   never to resolve a contradiction.)
3. **Confirm every write** — show before/after, apply only on approval.
4. **Rollup floor** — minimum cluster size 3; rollup importance ≤ max(child).
5. **Never hide user-authored notes** without the user saying so.
