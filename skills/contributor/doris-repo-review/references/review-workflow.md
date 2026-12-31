# Detailed Review Workflow

Detailed reference for `SKILL.md` steps 4–10.

## Step 4 & 4.1 — Initial Risk Scan and Premise Checks

Write the result into `$CTX/ledger/00-main-risk-scan.md`, each entry carrying: an ID, the changed
files/lines involved, the related mechanism to inspect, why it is suspicious, the upstream or
downstream files that must be read alongside it, the **specific question** a risk-focused
subagent has to answer, and a **premise check**.

An empty risk scan means you have not understood the PR yet - go back and read it; do not skip
this step.

### 4.1 Check every risk premise before assigning coverage

A risk item always rests on a premise: "this used to be X and is now Y", "nothing validates Z",
"only one caller does W". If the premise is false the subagent spends its entire budget proving
you wrong, and you learn nothing you could not have learned in thirty seconds.

So each entry gets one more field:

```
  Premise:        <the one factual claim the whole item rests on>
  Premise check:  <a single command that confirms or kills it>
  Premise result: <confirmed | FALSE - item dismissed | cannot be checked cheaply>
```

Run every one of them **before** step 5. The check is nearly always a one-liner against the merge
base (`MERGE_BASE` in `meta.env` — not `BASE_SHA`, which is the target-branch tip and may hold
commits the PR never saw; `TARGET_AHEAD` says how many):

```bash
git show "$MERGE_BASE:path/to/File.java" | grep -n 'thing I think is new'
git show "$MERGE_BASE:path/to/File.java" | sed -n '120,140p'
rg -n 'symbol' --files-with-matches            # "only one caller" claims
```

A premise that comes back FALSE does not become a subagent - it becomes a row in "Considered and
Dismissed" with the command as its evidence. That row is worth as much as a finding: it is the
part of the review that says "this was checked", and it costs one command instead of one agent.

A premise you genuinely cannot check cheaply is fine - dispatch it, and say in the prompt that the
premise is unverified so the subagent checks it first and stops early if it fails.

---

## Step 5 & 5.1 — Subagent Dispatch and Two-Wave Round 1

| Type | Count | Responsibility |
|---|---|---|
| Full-review subagent | 1-3 (depending on PR complexity) | Each owns one slice; **their union must cover the whole PR** and every checkpoint the skill requires |
| Risk-focused subagent | one per suspicious mechanism | Answers exactly one question from the risk scan, independently of the full-review subagents |

Split by **module or mechanism** (for example "FE SPI interface and load path", "Ranger plugin
implementation and class loading", "build scripts and packaging/deployment"), not by dividing the
file count evenly - a split that lands in the middle of a mechanism leaves both halves unable to
see the bug. Give every subagent its own ledger file, `$CTX/ledger/sub-<round>-<id>.md`.

Take the prompts from `references/prompts.md`: section A (shared preamble) plus section B
(full review) or section C (risk-focused), substituting `{CTX}` / `{REPO_ROOT}` (= `$WORKDIR`) /
`{BASE_SHA}` / `{HEAD_SHA}` / `{ROUND}` / `{AGENT_ID}` / `{FOCUS}`. **Every subagent prompt must
state the ledger directory and the path of that subagent's own file.** Section D of that file is a
catalogue of the techniques that actually find things - name the one you want in each prompt
rather than leaving the subagent to invent a method.

> **One implementation difference from CI**: CI uses a single `subagent_review_findings.md` with
> sections; locally, concurrent writes to one file collide on patch, so this becomes **one file per
> owner** under `ledger/`. The semantics are unchanged - a single shared source of truth, everyone
> reads all of it, each writes only their own, the main agent merges.

### 5.1 Round 1 goes out in two waves

The deduplication rule ("read every file in `ledger/` before reviewing") cannot work in round 1:
every subagent starts at the same instant against an empty directory. In practice three agents
independently rediscover the same defect and three budgets buy one finding.

So round 1 - and only round 1 - is dispatched in two waves:

- **Wave A: the full-review subagents.** All of them concurrently, as before. They own the slices,
  so their coverage is what the union has to span.
- **Wave B: the risk-focused subagents.** Dispatched once wave A returns, concurrently among
  themselves. They read wave A's ledger files first, so a mechanism wave A already settled becomes
  a duplicate note instead of a second investigation, and a risk item wave A has already answered
  is dropped before it costs anything.

Two things make this cheap rather than slow. Wave A is the long pole either way. And the main
agent is not idle in between - it merges wave A (step 6) while wave B runs.

Where two waves genuinely will not fit - a small PR, or a risk item so specific that no
full-review slice touches it - dispatch everything at once and **pre-seed the ledger instead**:
before spawning, write into `00-main-risk-scan.md` the defects you already expect each slice to
surface, so a concurrent agent can recognise one of yours and mark it duplicate rather than
writing it up from scratch.

From round 2 onward the ledger is populated, so all subagents of a round go out together.

---

## Step 6 & 6a — Merging, Classification, Regressions, and Coverage

**Re-read the entire `ledger/` directory every time a subagent returns**, then process each
candidate into `$CTX/ledger/main-merged.md`:

- **Verify**: read the code yourself to confirm it; do not take a subagent's conclusion at face
  value. The common failure modes are treating a local pattern that an upstream guarantee already
  covers as a bug, and an "if A then B" whose A has no concrete scenario.
- **Deduplicate**: against the existing candidates and against the existing comments in
  `pr_review_threads.md`.
- **Assign a status**: `accepted` / `dismissed_with_evidence` / `duplicated`. A dismissal must come
  with concrete code evidence, which goes verbatim into the document's "Considered and Dismissed".
- **Classify**: give every accepted candidate exactly one `Category` from the closed vocabulary
  of `references/doc-templates.md` — `functional-bug`, `functional-loss`, `data-error`,
  `resource-leak`, `performance`, `observability`, `test-coverage`, `wording`, `maintainability`
  — naming its *consequence*; the domain (concurrency, lifecycle, compatibility, config, …) goes
  in a parenthesis after it. The verifier rejects any other value.
- **Flag regressions**: for every accepted candidate decide `Regression: yes | no` against the
  **merge base** — does HEAD behave differently from `git show $MERGE_BASE:<path>` in a way the PR
  body does not declare as intended? Not `$BASE_SHA`: when `TARGET_AHEAD` is non-zero the target
  branch has commits the PR never saw, and a fix that landed there is absent at HEAD without the
  PR having removed anything (a normal merge keeps it) — that is not a regression, and a semantic
  merge concern, if there is one, is its own row. Record the flag and its evidence in
  `main-merged.md`; it becomes the mandatory `Regression` line of the finding. Then apply the
  severity floors of `references/doc-templates.md`: a regression in `functional-bug`,
  `functional-loss`, `data-error`, `resource-leak`, or `performance` is **at least `Major`**, and
  for a PR presented as behaviour-preserving every undeclared differing cell of the differential
  table is such a regression. A regression in the other four categories is judged by its
  consequence, but below `Major` it needs a written *Severity rationale* saying why the behaviour
  change is acceptable. Severity is the consequence when it triggers, not the probability; "narrow
  trigger", "cloud only", "one-line fix" and "no wrong result" are not discounts.
  `verify-review-docs.py` rejects a floored regression rated `Minor`/`Nit` and a non-floored one
  without a rationale, so decide it here, not at document time.
- **Check memory accounting before treating a finding as observability.** Apply the
  [memory-enforcement rule](doc-templates.md#memory-accounting-used-for-enforcement):
  a PR-introduced or worsened tracking error that can change query or workload-group memory
  enforcement is at least `Major`, even if it is triggered by diagnostic code.
- **Severity challenge before a downgrade**: when you intend to rate a candidate below what its
  subagent proposed, or to dismiss a `functional-bug` / `functional-loss` / `data-error` /
  `resource-leak` candidate, first write the
  *Severity rationale* (consequence when it triggers, who notices, what stays leaked or wrong, why
  that is not `Major`) into `main-merged.md`, then dispatch **one** severity-challenge subagent with
  the prompt of `references/prompts.md` section E — its only job is to argue the higher severity
  from primary sources. Finalize the severity only after it returns, and carry the rationale into the
  finding. It is one short agent; skipping it is how apache/doris#67900 shipped a `Minor` that the
  next reviewer had to send back as a must-fix.
- **Fill the risk items back in**: update `Status` and `Final conclusion` for every entry in
  `00-main-risk-scan.md`.

When this step ends, **no candidate may be left without a status, a category, a regression flag,
or — where it was downgraded or is a non-floored regression below `Major` — a severity rationale**.

### 6a. Coverage report

```bash
$S/coverage-report.sh --ctx "$CTX"
```

It is mechanical, not a judgement: it walks `pr_changed_files.txt` and reports which changed files
no ledger file has so much as mentioned. Finding "13 changed files nobody opened" is a job for
`grep`, not for a subagent in round 3 - and knowing it after round 1 is what lets round 2 be
aimed instead of guessed.

Its output is an input to the next round's slicing, and to the verdict: **a file nobody read is
not a file with no findings.** Either cover it in the next round or read it yourself in step 8.

---

## Step 7 — Convergence Loop (at most 3 rounds)

One round = step 5 + step 6 + step 6a. Record the outcome in the `Convergence Rounds` table of
`main-merged.md`, one row per round with: subagents, new candidates **by severity**, coverage gaps
remaining, verdict.

**Convergence is about the verdict, not about the count.** The rounds exist to make you confident
in the answer you are about to give - which findings block the merge - not to empty the well of
Nits. A large PR will yield another Minor for as long as you keep looking, and a rule that waits
for that to stop combined with the re-slicing rule below can never terminate.

So a round **converges** when both hold:

- it produced **no new `Blocker` and no new `Major`**, and
- the step-6a coverage report is clean - every changed file has been read by somebody.

Then go to step 8, and record in the documents that the verdict has been stable since round N.

Otherwise start another round: **re-slice the coverage** based on what this round taught you (do
not re-dispatch the same split unchanged), and add risk-focused subagents for any newly suspicious
mechanism. Aim the new round at where severity actually came from, not at what is left over.

- **Cap of 3 rounds.** If the cap is reached while `Blocker`/`Major` candidates are still
  appearing, or while coverage gaps remain, finish normally but state in the verdict and in
  "Coverage and Limits" that **this review did not converge**, and say which of the two conditions
  failed.
- If the cap is reached with only `Minor`/`Nit` still trickling in, that is **converged**, and the
  documents should say so plainly: "the verdict was settled at round N; later rounds added only
  Minor and Nit findings". Do not report a converged review as a failed one.
- **A round that returns only Nits is a stop signal, not a reason for another round.** Record the
  yield (agents spent, findings by severity) so the next person can see where the returns fell off.

---

## Step 8 — Prepared CI Review Summary

For section 3.0 reviews, the coordinator finalizes `proposal.json` after the lead's
sweep. Immediately after the opening conclusion in `body`, include exactly one short
line starting with `**Review process**`, even when there are no findings.
Update it in place on resume. Keep inline `comments`, the proposal schema and local
PASS receipts unchanged.

Use the proposal's `rounds` and the merged ledger to say what was checked, who led
and how many distinct coverage reviewers returned work. Count a returning reviewer
once across rounds. Exclude the selector, lead and failed assignments.
Mention the risk rating only if assessed.
Name models and efforts only when verified for the role. Omit unknown details.
Keep the routing record, prompts and internal identifiers private. Describe source
inspection as such and flag incomplete coverage or non-convergence when applicable.

Example with two distinct reviewers and verified model settings

> **Review process** · GPT-6.3 Astra (xhigh) rated this change high risk and led 2 rounds. Two GPT-6.2 Sol (xhigh) reviewers traced cache refresh across FE versions during a rolling upgrade.

---

## Step 9 — Document Naming and Requirements

Write them into `review-docs/` in the **current directory** (`mkdir -p` it if needed), named by the
head that was actually reviewed:

```
review-docs/pr-<N>-review.<head7>.en.md      e.g. pr-66770-review.3f45815.en.md
review-docs/pr-<N>-review.<head7>.zh.md
review-docs/pr-<N>-review.en.md              symlink -> the newest of the above
review-docs/pr-<N>-review.zh.md              symlink -> the newest of the above
```

**Never overwrite an earlier run's document.** The head sha is in the name precisely so a re-review
cannot destroy what the last one concluded: that record is the only way to answer "was this
considered last time, and dismissed with what evidence?" - and once it is gone, it is gone, because
`review-docs/` is untracked. The two unsuffixed names are convenience symlinks, so anything that
links to them keeps working while the history accumulates behind them.

Point `verify-review-docs.py` at the real files, not the symlinks. If a document for this exact head
already exists, you are re-running against an unchanged head: overwrite that one, and only that one.

`references/doc-templates.md` holds the templates, the anchor format, and the verdict rule
(`Blocker`/`Major` → REQUEST_CHANGES; only `Minor`/`Nit` → APPROVE). The essentials:

- The two documents are **equivalent in content**: same finding IDs, same order, same anchors. The
  Chinese one is a real Chinese review, not a word-for-word translation; identifiers, paths, log
  messages, config names, code snippets, and the severity words stay in their original form.
- The document header must state: the PR link and state, the **head sha actually reviewed**, the
  diff range, the review directory (`WORKDIR`), and the `branch check` / `commit check` results
  from step 1.
- Every finding must carry: a severity, a `Category` from the closed vocabulary, a
  `Regression: yes | no` line (with the merge-base evidence), a `path:line` anchor, a verbatim
  snippet, and the four parts **what is wrong / why it happens / when it bites / suggested fix** —
  plus a **severity rationale** whenever the severity is below what a subagent proposed, or a
  regression in `observability` / `test-coverage` / `wording` / `maintainability` is rated below
  `Major`. Give a diff patch when the fix is small and self-contained; use prose only for
  architectural problems.
- The "Critical Checkpoints" table needs a conclusion per row; mark a non-applicable one `n/a` with
  a half-line reason - **never delete the row**.
- "Response to Review Focus" answers each of the user's focus points.
- "Considered and Dismissed" lists every excluded suspicion together with its evidence.
- "Coverage and Limits" states: what was read in depth versus skimmed, how the subagents were
  split, what was not verified locally (builds, tests, anything needing a real cluster), the
  uncommitted changes from `worktree_status.txt` that were excluded, **which earlier runs of this
  PR this one builds on** (heads and dates from `prior_runs/`, or "first review of this PR"), and
  **whether the review converged** in the sense of step 7 - naming the round after which the
  verdict stopped moving, and, if it did not converge, which of the two conditions failed.

Verify the documents (mandatory):

```bash
python3 $S/verify-review-docs.py --ctx "$CTX" \
    --doc review-docs/pr-<N>-review.en.md \
    --doc review-docs/pr-<N>-review.zh.md
```

It validates the reviewed head, anchors, EN/ZH finding order, severities, categories and
regression flags, the category-aware regression floor, the rationale a non-floored regression
below `Major` needs, verdict, rounds, and convergence. Fix every error before continuing — and if
the error is "is a regression in category … but rated Minor", the fix is the severity (and with it
the verdict), not the flag and not the category.

---

## Step 10 — Posting the PASS Comment

**Only when the verdict is APPROVE**, the review converged, and step 9 passed. A
REQUEST_CHANGES or non-converged review posts nothing - say so in the closing report and stop. A
regression in a floored category can only exist inside a REQUEST_CHANGES, so it never reaches the
poster; a `Regression: yes` in `observability` / `test-coverage` / `wording` / `maintainability`
rated `Minor` / `Nit` does reach it, and the receipt must disclose every one of them.

Write the notes and run the poster once:

```bash
# At most 5 bullets, each anchored where it can be. Every finding flagged `Regression: yes`
# comes first, named with its ID and category; the poster refuses to post without notes when
# such a finding exists. Skip the file only when there is nothing to say and no regression.
cat > "$CTX/pr-comment-notes.md" <<'EOF'
- F-01 (observability, undeclared behaviour change) `fe/fe-core/src/main/java/org/apache/doris/X.java:214` — <what changed and why it is acceptable>
- `fe/fe-core/src/main/java/org/apache/doris/Y.java:88` — <what the maintainer should know>
EOF

$S/post-pass-comment.sh --ctx "$CTX" \
    --notes-file "$CTX/pr-comment-notes.md"
```

The poster reads model, effort, and commit from `review-runtime.json`; it invokes
`verify-review-docs.py` itself for verdict, findings, regression counts, rounds, and convergence;
then it rechecks the live PR head. A refusal is final. The normal flow posts immediately; `--dry-run` exists only for
maintainer testing. Same account plus same commit updates the existing comment, while a new commit
creates a new one. Keep the schema in `references/pr-comment-format.md` machine-generated.
