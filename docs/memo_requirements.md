# Engineering Memo · requirements (from the capstone guideline, pasted 2026-12-05)

One consolidated PDF: the story of how the product was engineered, plus links to the proof of concept. An evidence-backed engineering memo, not a pitch deck. It supports the live interview (Dec 9) and is not graded separately.

## Section 1 · The Product
- Who it's for; what problem it solves
- One working user journey
- System diagram
- The two AI capabilities
- Working links to the proof of concept (app, shareable workflow, repository, other artifacts)
- Brief access/setup instructions; known limitations
- If it can't be shared directly: how it will be demonstrated live
- **Never include passwords, API keys or other secrets**

## Section 2 · The Engineering Investigation (use these subheadings)
- **Baseline and failure probes:** initial version; eight distinct test cases (incl. two intentional failure probes); expected behavior, scoring criteria, actual results, evidence
- **What happened inside:** one annotated execution trace / workflow history from a meaningful run; diagnosis of what happened and why
- **Experiments and outcomes:** two deliberate changes; observations, hypotheses, before-and-after retests using relevant baseline cases, regressions, keep/revise/revert decisions
- May use one test comparison table with supporting screenshots and annotations. Don't create separate test sets per subheading.

## Section 3 · The Product Reflection
- What works now and what remains fragile
- How desirability–feasibility–viability assumptions changed
- The meaningful outcome metric to track with real users

## Section 4 · Next Steps
- The single most important next improvement, why it matters, how to test it

## Rules
- Every important claim backed by own evidence (screenshot, trace, test table, version history, or relevant AI working conversation).
- No fictional testing story written after the fact. Real mistakes, discarded approaches and unsuccessful experiments are strong material.

## Where our material is
| Memo part | Source in repo |
| --- | --- |
| Baseline and failure probes | `docs/baseline_tests.md` (results table + records), `evidence/` |
| What happened inside | `docs/run_analysis_T7.md` |
| Experiments and outcomes | E1, E2 (to do) |
| Patterns, surprises, DVF notes | `docs/memo_notes.md` |
| Discarded approaches / real mistakes | 404 model retirement, 503 overload → lite model, secrets.toml quoting, label-shadowing crash, UI rounds, React redesign postponed (see conversation history) |
