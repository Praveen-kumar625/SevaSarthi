# Evaluation table — real counts only (cycle 22, 26 Dec 2026)

Every number below is copied from a recorded run in
`docs/TEST_RESULTS.md`, `docs/CITATION_AUDIT.md`, or the cycle 21–22
run noted in the last row. Deterministic/offline results are never
presented as live-agent accuracy: no live LLM, voice or RAG accuracy
score exists yet, and none is claimed here.

| Evaluation | What it measures | Result | When / source |
|---|---|---|---|
| Golden offline eval (`tests/test_golden_eval.py`) | 76 parametrized Hindi/Hinglish/English cases (service/document keywords, slot selection, guest FAQ routing, citation gate, PII, complaint honesty) + canonical-hours and citation-audit invariants; no LLM calls | 90/90 passed | Cycle 10, `docs/TEST_RESULTS.md` |
| Citation audit (`scripts/citation_audit.py`) | Knowledge-base files carrying source/date metadata; fee claims verified against an official source | 40 files scanned; 0 with source metadata; 0 with date metadata; 58 fee claims, 58/58 unverified | Cycle 10, `docs/CITATION_AUDIT.md` |
| Grounded pack (cycle 21) | Services with official URL + accessed date per fact; conflicted fees blocked from being presented as final | 3 services (passport, driving licence, birth certificate), accessed 2026-12-26; 1 conflict flagged (passport ₹2,500 vs ₹1,500) with deterministic conflict reply in Hindi/English | Cycle 21, `data/grounded_pack.json` |
| Knowledge benchmark | 22 live-agent cases defined in `docs/KNOWLEDGE_BENCHMARK.md` | Defined, NOT run against the live agent; no accuracy score | Cycle 10, `docs/TEST_RESULTS.md` |
| Python suite, key-free (excl. live-key modules) | Whole deterministic backend: auth, PII, citation, handoff, golden, dashboard metrics, adversarial | 368 passed, 46 skipped, 2 warnings | Cycle 14, `docs/TEST_RESULTS.md` (cycles 17–20 counts land in their own entries) |
| Frontend unit tests (Vitest) | SSE parser, Hindi/English key parity, shortcuts, speech, BYOK, API error mapping | 24/24 passed in 3 files | Cycle 15, `docs/TEST_RESULTS.md` |
| Frontend E2E (Playwright, mock SSE) | 14 citizen journeys × mobile Pixel 7 + desktop Chrome, incl. axe (no critical/serious), XSS-as-text, 429/500 retry, BYOK masking | 28/28 passed | Cycle 15, `docs/TEST_RESULTS.md` |
| Lighthouse mobile (local preview) | Performance / accessibility / best-practices / SEO | 100 / 100 / 100 / 91 (SEO before robots.txt; re-run pending, no new score claimed) | Cycle 3, `docs/TEST_RESULTS.md` |
| Cycles 21–22 targeted run | New grounded-pack/conflict/cite-or-refuse + CI/docs guard tests, with cycles 13–14, golden and PII/citation suites | See the cycles 21–22 entry in `docs/TEST_RESULTS.md` for the exact count of the final run | Cycle 22 |

## How to read this for the jury

- Strongest honest claim: deterministic safety behaviour (citation
  gate, conflict guard, PII masking, authz) is tested offline with
  the counts above.
- Weakest point, stated plainly: knowledge-base fees outside the
  3-service grounded pack are unverified (58/58), and live-agent
  Hindi/English answer quality has no measured score yet. The
  22-case benchmark plus a 30–50 question Hindi/English gold set
  (research report section 10, item 3) is the next eval step.
