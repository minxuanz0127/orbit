# Capstone Project

Your capstone is an opportunity to turn your idea into a working AI-native product. Whether you're building a productivity assistant, a learning tool, a creative experience, a specialized research agent, or something entirely new, start with a meaningful user problem and design a product that addresses it.

You may use free no-code or low-code tools, AI-assisted coding, or conventional programming 🫡. There is no preferred stack: what matters is whether your system works and whether you understand the decisions behind it.

A functioning product is required, **but** focus of this capstone is your process. You'll establish a baseline, test realistic and difficult cases, investigate what happened inside the system, and make deliberate improvements supported by evidence. Be honest about what worked, what failed, and what you would change.

You'll finish with a **live, one-on-one review with the instructor or learning assistant**. You'll demonstrate an end-to-end user journey, walk through your tests and experiments, and explain the choices you made. We may give your product an unfamiliar input, ask you to diagnose an unexpected result, or discuss what you'd improve next.

> **A well-documented failure with a thoughtful diagnosis is worth more than a flawless demo you cannot explain.**
> 

---

# Build the Minimum Working Product

Start from your AI Capstone Proposal, but don't treat it as an unbreakable contract. Your idea may evolve as you test it. Explain meaningful pivots rather than hiding them.

Your project must:

1. **Work end to end.** A user can provide meaningful input, the AI system does useful work, and the user receives an inspectable result or completed action. 
    - <u>**At least one core user journey must function in the final demonstration.**</u>
2. **Use at least two meaningful AI-system capabilities.** Choose the ones that genuinely support the user problem: grounded retrieval/RAG, a tool-using agent, persistent memory/state, purposeful multistep orchestration, multimodal intelligence, or another equivalently substantive capability you can explain. 
    - <u>**Evaluation and observability are mandatory for everyone and do not count toward the two capabilities.**</u>
3. **Be more than a generic chatbot wrapper.** A themed system prompt and a polished chat screen aren't enough. Show why the system's knowledge, state, actions, workflow, or specialized interactions make it useful.
4. **Remain understandable.** Be able to explain how input moves through instructions, context, tools, models, checks, and output. No minimum number of APIs, agents, vector databases, or lines of code.
5. **Use tools you can access without paying.** Free no-code, low-code, and coding options are welcome. Never expose personal or confidential information, and do not include credentials in shared materials.

A product doesn't need to be production-ready or visually luxurious. But if you promise a core feature, it should actually work. During the one-on-one, we'll test an ordinary user journey, not just watch a prerecorded happy path.

# Test, Diagnose, and Improve

This is the heart of the capstone. You will conduct **one engineering investigation**: test your initial product, examine what happened in a real run, make two deliberate changes, and explain what you learned.

## Step 1 · Establish Your Evals

**Before optimizing**, save a version of your working product—or the earliest functional prototype you can meaningfully test (for example, a GitHub commit or a saved no-code workflow version). Use the evaluation plan from your proposal, refining it when necessary.

Create and run **at least eight distinct test cases** against that initial version. Include:

- **Normal use:** Tasks your intended users would realistically perform.
- **Edge cases:** Difficult, ambiguous, or incomplete inputs.
- **Failure probes:** At least two intentional attempts to break the product or test its boundaries. These **count as part of the eight cases**, not additional tests.

Failure probes should fit your product. For example, try conflicting information, missing tools or data, requests outside the intended scope, misleading retrieved material, stale memory, repeated actions, or an unsafe action the system should refuse.

For each case, **define successful behavior before scoring**. Record the input, expected behavior, actual outcome, pass/fail result (or clear rubric score), and supporting evidence. You may use human review, deterministic checks, a separate AI judge, or a sensible combination.

Include representative screenshots, outputs, or traces. A perfect score may mean the tests were too easy: challenge the parts of your system most likely to fail.

## Step 2 · Investigate One Actual Run

Choose **one meaningful, failed, or surprising run** from your baseline tests or later experiments. Reconstruct what happened inside the system and explain what the evidence reveals.

Depending on your platform, inspect relevant details such as:

- The instructions and context supplied to the model.
- Retrieved passages, tool calls and returned results.
- Memory or state reads and writes.
- Intermediate steps, checks, retries and the final output.

Go beyond saying “the AI hallucinated.” Explain where the behavior originated: was the issue in the prompt, available context, tools and verification (harness), or the system's retry/stop behavior (loop)? More than one layer may contribute.

You do **not** need a paid observability service. Workflow histories, accessible logs, conversation transcripts and annotated screenshots are acceptable when they genuinely reveal what happened.

**This is a deep dive into one run—not another set of tests.**

## Step 3 · Experiment and Improve

Conduct **at least two deliberate engineering experiments** based on what you observed. An experiment is not simply asking AI to “make it better” or changing random settings.

For each experiment:

1. **Observation:** What specific weakness or opportunity did you notice?
2. **Hypothesis:** What change do you expect to help, and why?
3. **Change:** What exactly did you modify—such as prompt/context structure, retrieval, tool use, memory, verification or retry rules?
4. **Retest:** Rerun relevant cases from your original eight using the same scoring criteria. Include an earlier passing case when useful to check for regressions.
5. **Result:** What improved, got worse or stayed the same? Show before-and-after evidence.
6. **Decision:** Keep, revise or revert the change, and explain why.

**You do not need eight new tests for each experiment.** Reuse the relevant baseline cases for fair comparisons. Add new cases if you discover an important failure your original tests missed, but distinguish them from the original baseline.

A single comparison table can organize the evidence:

| Test case | Expected behavior | Baseline | After experiment 1 | After experiment 2 |
| --- | --- | --- | --- | --- |
| Case 1 | Defined success criteria | Pass/Fail | Pass/Fail or Not retested | Pass/Fail or Not retested |
| Case 2 | Defined success criteria | Pass/Fail | Pass/Fail or Not retested | Pass/Fail or Not retested |
| Continue for all eight baseline cases |  |  |  |  |

Failed experiments still count when they are well designed and honestly analyzed. A change that makes the product worse can teach you something important.

## Step 4 · Explain What You Learned

Summarize your findings:

- Which behaviors worked reliably, and which remained fragile?
- What did inspecting the actual run reveal?
- Which engineering changes helped, failed or introduced regressions?
- What safeguard did you implement, or which safeguard would you prioritize next?

**Required investigation evidence, at a glance:** Eight baseline cases (including two intentional failure probes), one detailed run analysis, and two hypothesis-driven experiments with relevant before-and-after retests. The same genuine evidence can support multiple parts of the grading rubric.

**You're evaluated on the quality of the investigation—not on proving that AI always improves when you change something.**

# Revisit the Product, Not Just the Model

Go back to the desirability–feasibility–viability analysis from your proposal.

Now you've built and tested something. Your assumptions may have changed.

Briefly answer:

- **Desirability:** What have you actually observed about user value? What remains an assumption?
- **Feasibility:** Which part turned out more difficult or fragile than expected?
- **Viability:** What would likely cost money at real scale—model calls, tools, infrastructure, human review? What pricing or sustainability approach would you investigate?
- **Product success:** What single meaningful outcome metric would you track if real people started using this product?

You don't have to acquire paying customers, prove retention, or build a complex financial model. Make an evidence-based judgment at the appropriate scale for a student proof of concept.

---

# The Engineering Memo · Your Main Deliverable

Your main written artifact is **one consolidated PDF** containing the story of how you engineered the product **and the links needed to access your proof of concept**. Think of it as an evidence-backed engineering memo, not a promotional pitch deck. The memo supports your live interview; it is **not graded separately**.

Use this structure:

## Section 1 · The Product

Who it's for; what problem it solves; one working user journey; system diagram; your two AI capabilities; and **working links to the proof of concept** (app, shareable workflow, repository, or other relevant artifacts). Include brief access/setup instructions and any known limitations. If the product cannot be shared directly, say how you will demonstrate it live. Never include passwords, API keys, or other secrets.

## Section 2 · The Engineering Investigation

Tell the story of your testing and iteration, using these subheadings:

- **Baseline and failure probes:** Your initial version; eight distinct test cases (including two intentional failure probes); expected behavior, scoring criteria, actual results and evidence.
- **What happened inside:** One annotated execution trace, workflow history or equivalent evidence from a meaningful run; your diagnosis of what happened and why.
- **Experiments and outcomes:** Two deliberate changes; observations, hypotheses, before-and-after retests using relevant baseline cases, regressions, and keep/revise/revert decisions.

You may organize the evidence in one test comparison table with supporting screenshots and annotations. Do not create separate sets of tests just to satisfy these subheadings.

## Section 3 · The Product Reflection

What works now and what remains fragile; how your desirability–feasibility–viability assumptions changed; and the meaningful outcome metric you would track if real people used the product.

## Section 4 · Next Steps

The single most important improvement you would prioritize next, why it matters, and how you would test whether it works.

**For every important claim, show your own evidence.** A screenshot, trace, test table, version history, or relevant AI working conversation should let someone else see how you reached the conclusion.

Don't ask an AI to write a fictional testing story after the fact. Real mistakes, discarded approaches, and unsuccessful experiments are often the strongest material in the memo.

# 1:1 Final Interview

The product and engineering memo are required, but neither receives a separate submission grade. Instead, they provide the evidence you will demonstrate, explain, and defend during the interview.

This is an **interviewer-led technical conversation**, not a rehearsed sales pitch or a slide-design contest. Bring your functioning proof of concept, the memo, and access to your testing and iteration evidence.

Expect to:

1. **Demonstrate** a real end-to-end user journey, potentially with a new input chosen by the interviewer.
2. **Explain** your two meaningful AI capabilities, architecture, and engineering choices.
3. **Walk through** your baseline evaluations, failure probes, and before/after experiments.
4. **Reconstruct** one real run from available evidence and diagnose a failure or surprising result.
5. **Reason aloud** about a new requirement, unexpected behavior, tradeoff, or next improvement.

The interview questions may differ from the examples in the rubric. The goal is to assess whether you genuinely understand your own system and can make sound engineering decisions when challenged.

**You're not expected to have a perfect product. You're expected to understand the product you built.**

# What You Submit

Submit **one consolidated engineering memo (PDF) through Supaclass**, consistent with the course's other assignments.

Your PDF must contain:

1. **Proof-of-concept links and access instructions:** Include working links to your app, shareable workflow, repository, demo, or other relevant artifacts **within the memo itself**. Explain how to access or run the product, any prerequisites, and known limitations. If direct sharing isn't possible, explain how the instructor will inspect it during the live session.
2. **Engineering investigation:** Your baseline evaluation (eight cases, including two failure probes), one meaningful run analysis, two before-and-after engineering experiments, and what you learned.
3. **Supporting evidence:** Screenshots, test tables, execution traces, AI working conversations, and relevant workflow histories, run logs, commits, or iteration records. Embed key evidence in the PDF; add links to longer supporting material where useful.

You must also attend the **live one-on-one interview** with access to your functional product and evidence.

Never include credentials, secrets, or sensitive personal information in the memo or shared links.

If your project pivots from your approved proposal, briefly describe the original plan, what you learned, and why you changed direction.

# Rubric · 100 Points

The following are **nine scoring dimensions with example interview prompts**, not a fixed script. An interviewer may combine questions, explore a surprising result, or introduce a new scenario while still scoring each dimension.

| Interview focus | Points | Example question or demonstration |
| --- | --- | --- |
| **User Problem & Value** | 5 | Who is this product for, what problem does it solve, and why is AI useful here? |
| **Live Product Demonstration** | 15 | Show a meaningful end-to-end journey using the actual proof of concept. What works reliably, and what are its limitations? |
| **Two Meaningful AI Capabilities** | 10 | Identify your two capabilities, show where they operate, and explain why each matters to the experience. |
| **System Design & Technical Judgment** | 10 | Walk through how an input becomes an output, including relevant context, tools, models, state, and checks. Why did you design it this way? |
| **Baseline Testing & Evaluation** | 15 | Show your eight baseline cases. How did you define success, score results, and choose cases that genuinely challenge the product? |
| **Failure Probes & Safeguards** | 10 | Walk through your two intentional failure probes (included in the eight cases). What happened, and what boundary or safeguard matters most? |
| **Run Reconstruction & Diagnosis** | 10 | Select one real run. What happened inside the system, what caused the result, and what evidence supports your explanation? |
| **Experiments & Engineering Iteration** | 20 | Explain two deliberate experiments: your hypotheses, exact changes, relevant before/after retests, regressions, and keep/revise/revert decisions. |
| **Product Metrics** | 5 | Describe a meaningful outcome metric you would track if real people used the product. |
| **Total** | **100** |  |
| **Extra Credit** | 10 | Two additional test-case Investigations |

**What earns strong interview marks:** Concrete explanations supported by your real product and evidence, honest discussion of failures and tradeoffs, and sound reasoning about engineering decisions. Unsupported claims, rehearsed descriptions without understanding, or inability to explain your own system will limit the score.

A polished interface or perfect-looking demo is not enough. The interview rewards the engineering judgment behind the product.

**Remember:** The product is what you built. The capstone is what you learned by building it.

Anyone can ask AI to generate an impressive demo. Your challenge is to show that you can engineer the system behind it, evaluate whether it works, explain where it fails, and make it better on purpose.

**That's what engineering an AI product means.**

---

# Extra Credit · Up to +10 Points

Want to go a little deeper into how your AI product behaves? You may earn **up to 10 bonus points** by investigating additional challenging test cases. This is optional and is **in addition to the regular 100-point capstone rubric**.

## Two Bonus Test-Case Investigations · Up to 5 Points Each

Choose **two new, distinct test cases** beyond your eight required baseline cases. Aim for situations that reveal something interesting about your product—an ambiguous request, conflicting information, a difficult input, a missing piece of context, or an unexpected behavior.

For **each** bonus case:

1. **Design the test (1 point):** Describe the input and what successful behavior would look like.
2. **Run it (1 point):** Show what your actual product did, supported by a screenshot, output, workflow history, or other genuine evidence.
3. **Investigate (2 points):** Look more closely at the result and explain why the system behaved that way, using the context, instructions, tool results, intermediate steps, or other evidence available to you.
4. **Reflect (1 point):** Explain one thing you learned and a change you might try next—or why the observed behavior is worth preserving.

You may investigate a **successful, failed, or surprising** run. You do **not** have to fix the issue, write code, add a new feature, or run another full engineering experiment to earn these points. We care about the quality of your investigation, not whether the system succeeds.

**How to submit:** Include a brief **Extra Credit** subsection in your existing engineering memo with the two cases and their evidence. Be prepared to walk through or reproduce an example during your **live 1:1 interview**. No separate PDF or presentation is needed.

**Important:** These must be **additional cases**, not two of your eight required tests or the same run already used for your required detailed investigation. Simply running more prompts without investigating the results is not enough. You may submit a third optional bonus case; only your **two strongest** will count, for a maximum of **+10 points**.