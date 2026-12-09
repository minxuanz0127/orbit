# Engineering Memo · requirements (from the capstone guideline, pasted 2026-12-05)

Full guideline text: [`capstone_guideline.md`](capstone_guideline.md). Original proposal DVF scores: Desirability 4/5, Feasibility 3/5, Viability 3/5.

## Checklist pulled from the whole guideline (not only the memo section)
- Submit ONE PDF via Supaclass. Links to app/repo/demo INSIDE the memo, plus how to access or run it, prerequisites, known limitations; if not shareable, how the instructor inspects it live.
- Pivot: briefly describe the original plan, what I learned, and why I changed direction.
- Baseline: save the version first (git tag). ≥ 8 distinct cases: normal, edge, ≥ 2 failure probes (counted in the 8). For EACH case: input, expected behavior defined BEFORE scoring, actual outcome, pass/fail or rubric score, evidence. Include representative screenshots, outputs or traces. A perfect score may mean the tests were too easy.
- Run analysis: ONE run. Instructions/context, tool calls, memory reads/writes, intermediate steps, checks, retries, final output. Name the layer: prompt, context, harness (tools/verification), loop (retry/stop). Annotated screenshots are fine.
- Experiments (≥ 2): observation, hypothesis, exact change, retest of relevant original cases with the SAME criteria (+ an earlier passing case for regressions), result with before/after evidence, keep/revise/revert. Suggested table: Test case | Expected behavior | Baseline | After exp 1 | After exp 2 (all eight cases, "Not retested" allowed). New cases must be marked as not baseline.
- Explain what I learned: reliable vs fragile; what inspecting the run revealed; which changes helped/failed/regressed; which safeguard I built or would prioritize.
- Product revisit (DVF): Desirability = what I actually observed about user value vs what is still an assumption. Feasibility = what was harder or more fragile than expected. Viability = what costs money at scale (model calls, tools, infrastructure, human review) and what pricing/sustainability approach to investigate. Product success = ONE meaningful outcome metric.
- Evidence for every important claim: screenshots, traces, test tables, version history (commits/tags), AI working conversations, run logs. Embed key evidence in the PDF; link longer material.
- Never credentials, secrets or sensitive personal info.
- Extra credit (+10): two NEW cases (not the 8, not the run-analysis run): design (input + success) · run (evidence) · investigate (why, from context/instructions/steps) · reflect (one learning + next change, or why to keep). A brief "Extra Credit" subsection in the memo.
- Interview rubric (100): User problem & value 5 · Live demo 15 · Two capabilities 10 · System design & judgment 10 · Baseline testing 15 · Failure probes & safeguards 10 · Run reconstruction 10 · Experiments 20 · Product metrics 5.
- Style asked by the user: written for the instructor/TA, plain language, first person ("I/my", not "we/our"), explain more rather than less (e.g. what each check means, especially failed ones).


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
