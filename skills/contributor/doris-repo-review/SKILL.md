---
name: doris-repo-review
description: Review an Apache Doris PR from a local clone with the same multi-agent, shared-ledger convergence workflow as the CI Code Review Runner. Use when the user supplies a PR to `/doris-repo-review`, asks to review a Doris PR locally, or asks for the CI-style review flow. Safely align only the current worktree to the exact PR head, refuse to disturb tracked local changes, write equivalent English and Chinese review documents with verified path-line anchors, and never build, test, or edit source. Treat a review as pipeline-equivalent only when an explicitly selected qualified reviewer uses a model-supported qualified effort (xhigh or max, plus ultra for Codex, and high for Gemini 4 Carbon), preferring GPT-6 Astra on Codex, Fable 5.1 on Claude Code, and Gemini 4 Carbon on Antigravity. After a converged APPROVE result, automatically post one machine-readable PASS comment bound to the reviewed commit.
---

# Local pipeline-style Doris code review

Reviews an Apache Doris Pull Request against the **current worktree only**, porting
`apache/doris/.github/workflows/code-review-runner.yml` locally: align to the exact PR head, read
the authoritative three-dot diff, run a risk scan + multi-agent shared-ledger loop (at most 3
rounds), and write equivalent EN + ZH documents under `review-docs/`. Never talks to a cluster.

Usage: `/doris-repo-review https://github.com/apache/doris/pull/66807 [focus...]` (or bare PR number).

Let `$S` be this skill's `scripts/` directory (default Claude Code install:
`~/.claude/skills/doris-repo-review/scripts`). Requirements: `git`, authenticated `gh`, `jq`,
`python3`, and full git history (`git fetch --unshallow` if shallow).

```bash
$S/align-to-pr.sh <PR> --check                                         # diagnose only
$S/align-to-pr.sh <PR> --out "$CTX/align.env"                          # step 1: align worktree
$S/prepare-review-context.sh --ctx "$CTX" --align "$CTX/align.env"     # step 2: gather context
$S/record-review-runtime.sh --ctx "$CTX" --model <id> --effort <eff>   # record qualified runtime
$S/coverage-report.sh --ctx "$CTX"                                     # step 6a: unread files
python3 $S/verify-review-docs.py --ctx "$CTX" --doc <en> --doc <zh>    # step 9: verify docs
$S/post-pass-comment.sh --ctx "$CTX" [--notes-file <file>]             # step 10: auto-post PASS
$S/save-run-state.sh --ctx "$CTX" --verdict ... --findings b,m,mi,n    # step 11: persist state
$S/review-runtime-policy.sh check <model> <effort>                     # reviewer eligibility
```

References (read on demand; full script/file inventory in [context-and-alignment.md](references/context-and-alignment.md)):
- [references/qualified-runtime.md](references/qualified-runtime.md) — selecting/delegating qualified lead & coverage reviewers
- [references/context-and-alignment.md](references/context-and-alignment.md) — alignment state table, `$CTX` outputs, `prior_runs/` cache, closing report
- [references/review-workflow.md](references/review-workflow.md) — premise checks, two-wave dispatch, ledger merge, regression floors, convergence, prepared CI summary, doc naming, PASS posting
- [references/prompts.md](references/prompts.md) — subagent prompt templates (sections A–E)
- [references/doc-templates.md](references/doc-templates.md) — EN/ZH document templates, categories, severity floors, memory-enforcement rule
- [references/pr-comment-format.md](references/pr-comment-format.md) — `doris-repo-review/v1` comment schema
- [references/ci-mapping-and-traps.md](references/ci-mapping-and-traps.md) — CI pipeline mapping and common traps

---

## 0. Ground rules

Before reading source, read [references/qualified-runtime.md](references/qualified-runtime.md) and
establish a qualified lead reviewer. If delegation is required, delegate the whole task. Without a
qualified runtime, produce local documents only and post no pipeline-equivalent PASS comment.

1. **Current directory only; never disturb local work.** Refuse to switch if tracked files are
   modified (never stash, reset, or delete branches). Every switch is `git checkout --detach`.
2. **Read-only review.** Never build, test, or edit repository source. Write locally only to
   `review-docs/` and `$CTX`. **At most one GitHub write:** the automatic PASS comment in step 10
   via `post-pass-comment.sh` after a converged APPROVE. No inline comments, reviews, labels, or
   PR-body edits.
3. **Single diff source:** `$CTX/pr.diff` and `$CTX/pr_changed_files.txt`. Never use `gh pr diff`,
   the web UI, or a hand-rolled `git diff`.
4. **Confirm paths before reading** via `pr_changed_files.txt`, `pr.diff`, prior command output, or
   `rg --files`.
4a. **Read external evidence when relevant** (pinned jars in `~/.m2/repository/...`, `-sources.jar`,
   vendored definitions, JDK classes) and cite the artifact and version.
5. **Do not stop at the first blocker** — cover changed files, related control flow, tests, and
   parallel/special-case paths.
6. **Every suspicion reaches a conclusion:** finding, excluded as already commented, or dismissed
   with code evidence in "Considered and Dismissed".
7. **Anchor every finding** with `path:line` (new-side) + verbatim snippet; pass `verify-review-docs.py`.

---

## 1. Align the current directory

```bash
CTX="<session scratchpad>/review-ctx"
$S/align-to-pr.sh <PR> --out "$CTX/align.env"
```

Relay `branch check` and `commit check` verbatim (`ahead:N` = unpushed commits excluded from
review). If `ALIGN_MODE=blocked`, relay the dirty files and ask the user to commit, stash, or use
another directory — never do it for them. Full behavior and `align.env` exports:
[references/context-and-alignment.md](references/context-and-alignment.md#step-1-details--align-to-prsh).

---

## 2. Prepare the context

```bash
$S/prepare-review-context.sh --ctx "$CTX" --align "$CTX/align.env" [--focus "<user focus>"] [--fresh]
$S/record-review-runtime.sh --ctx "$CTX" --model "<exact model>" --effort "<exact effort>"
```

If `BASE_SOURCE` differs from `PR base sha (matches CI)`, state that in the documents.
Keep `BASE_SHA` (target-branch tip, diff/PASS receipt) distinct from `MERGE_BASE` (what the code
did before the PR; used in steps 4.1 and 6 whenever `TARGET_AHEAD` is non-zero). If
`record-review-runtime.sh` refuses the runtime, continue with local docs only. Output table:
[references/context-and-alignment.md](references/context-and-alignment.md#step-2-details--prepare-review-contextsh).

### 2.1 Prior runs of the same PR are input, not history

`prepare-review-context.sh` copies prior merged ledgers into `$CTX/prior_runs/` from the stable
per-PR state directory. Read them in step 3: carry forward still-valid dismissals with original
evidence, note fixed accepted findings in one line, and compare content
(`git show <old head>:<path>`) after rebases. Empty `prior_runs/` means first review — state this
in "Coverage and Limits". Details:
[references/context-and-alignment.md](references/context-and-alignment.md#step-21-details--prior-runs-prior_runs).

---

## 3. Required reading (in this order)

### 3.0 Select reviewers for a prepared CI review

When a caller on Codex, Claude Code, or Antigravity supplies an aligned snapshot, requests
sections 3–8, and expects `proposal.json`, follow
[Prepared CI reviews](references/qualified-runtime.md#prepared-ci-reviews) once before the lead
reads source. Assigned leads/reviewers skip this step; local reviews use section 0's runtime.

### 3.1 Required reading by the review lead

1. `$WORKDIR/.claude/skills/code-review/SKILL.md` (fallback on older branches:
   `gh api repos/apache/doris/contents/.claude/skills/code-review/SKILL.md?ref=master`).
2. **Every** `AGENTS.md` in `$CTX/required_agents.txt`, read in full.
3. `$CTX/pr_review_threads.md` — do not re-raise covered issues unless this PR introduces a
   distinct instance.
3a. Everything under `$CTX/prior_runs/` (see section 2.1).
4. `$CTX/review_focus.txt` — respond to every focus point in the final documents.
5. All of `$CTX/pr.diff` and `$CTX/pr_commits.txt` (if > 5000 lines, read in chunks and note how
   in "Coverage and Limits").

---

## 4. Main-agent initial risk scan (before dispatching coverage reviewers)

Read the change and write `$CTX/ledger/00-main-risk-scan.md` with ID, files/lines, mechanism,
why suspicious, related files, specific question, and premise check. An empty scan means you have
not understood the PR yet.

### 4.1 Check every risk premise before assigning coverage

Run each entry's premise check against `$MERGE_BASE` (not `$BASE_SHA`) **before** step 5. A
`FALSE` premise goes directly to "Considered and Dismissed" with the command as evidence instead of
spending a subagent. Template and commands:
[references/review-workflow.md](references/review-workflow.md#step-4--41--initial-risk-scan-and-premise-checks).

---

## 5. Spawn the subagents

Use 1–3 full-review subagents (union covers the whole PR, split by module/mechanism) plus one
risk-focused subagent per suspicious mechanism. Use section 3.0's model/effort for prepared CI
reviews, or the lead's qualified settings locally. Prompts come from
[references/prompts.md](references/prompts.md) (A+B or A+C, naming techniques from D); give each
subagent its own ledger file `$CTX/ledger/sub-<round>-<id>.md`.

### 5.1 Round 1 goes out in two waves

Dispatch **Wave A** (full-review subagents) concurrently first, then **Wave B** (risk-focused
subagents) after reading/merging Wave A so Wave B deduplicates against Wave A's ledger. (If too
small to split, pre-seed `00-main-risk-scan.md` before dispatching all at once.) From round 2
onward, dispatch all subagents together. Details:
[references/review-workflow.md](references/review-workflow.md#step-5--51--subagent-dispatch-and-two-wave-round-1).

---

## 6. Main agent merges, verifies, deduplicates

Re-read the entire `ledger/` directory after every return and update `$CTX/ledger/main-merged.md`:

- **Verify** every candidate in source yourself; **deduplicate** against ledger and
  `pr_review_threads.md`.
- **Assign status** (`accepted` / `dismissed_with_evidence` / `duplicated`) — dismissals require
  concrete code evidence.
- **Classify** with one closed `Category` from `references/doc-templates.md`: `functional-bug`,
  `functional-loss`, `data-error`, `resource-leak`, `performance`, `observability`,
  `test-coverage`, `wording`, or `maintainability` (optional parenthetical domain).
- **Flag regressions** (`Regression: yes | no`) against `$MERGE_BASE` (not `$BASE_SHA`). An
  undeclared regression in `functional-bug`, `functional-loss`, `data-error`, `resource-leak`,
  or `performance` is **at least `Major`**. Other categories below `Major` need a written
  *Severity rationale*. Apply the
  [memory-enforcement rule](references/doc-templates.md#memory-accounting-used-for-enforcement).
- **Severity challenge before any downgrade** or dismissal of a functional/data/resource candidate:
  write the *Severity rationale* first, then dispatch one challenge subagent using
  [references/prompts.md](references/prompts.md) section E.
- Fill `Status` and `Final conclusion` back into `00-main-risk-scan.md`.

Full checklist: [references/review-workflow.md](references/review-workflow.md#step-6--6a--merging-classification-regressions-and-coverage).

### 6a. Run the coverage report at the end of every round

```bash
$S/coverage-report.sh --ctx "$CTX"
```

Unread files are not clean files — cover them next round or read them yourself in step 8.

---

## 7. Convergence loop (at most 3 rounds)

One round = step 5 + step 6 + step 6a. Log results in `Convergence Rounds` in `main-merged.md`.
A round **converges** when it yields **no new `Blocker`/`Major`** AND step 6a shows **no coverage
gaps** (Nits alone are a stop signal, not a reason for another round). At the 3-round cap, state
plainly whether the verdict settled or which condition failed. Details:
[references/review-workflow.md](references/review-workflow.md#step-7--convergence-loop-at-most-3-rounds).

---

## 8. Final sweep

Run `$S/coverage-report.sh --ctx "$CTX"` one last time; cover any remaining unread files yourself;
confirm every suspicion, every carried-forward dismissal from `prior_runs/`, and every applicable
Part 1.3 checkpoint has an explicit conclusion.

### Prepared CI review summary

For section 3.0 reviews, add one `**Review process**` line immediately after the opening
conclusion in `proposal.json`'s `body`. Exact rules and example:
[references/review-workflow.md](references/review-workflow.md#step-8--prepared-ci-review-summary).

---

## 9. Produce the two documents

Write equivalent EN + ZH documents under `review-docs/` named by the reviewed head (never
overwrite an earlier head's file; update the unsuffixed symlinks):

```
review-docs/pr-<N>-review.<head7>.en.md   (symlink: pr-<N>-review.en.md)
review-docs/pr-<N>-review.<head7>.zh.md   (symlink: pr-<N>-review.zh.md)
```

Follow [references/doc-templates.md](references/doc-templates.md) (`Blocker`/`Major` →
`REQUEST_CHANGES`; only `Minor`/`Nit` → `APPROVE`). Verify the real files (not symlinks):

```bash
python3 $S/verify-review-docs.py --ctx "$CTX" \
    --doc review-docs/pr-<N>-review.en.md \
    --doc review-docs/pr-<N>-review.zh.md
```

Fix every error before continuing. Complete checklist:
[references/review-workflow.md](references/review-workflow.md#step-9--document-naming-and-requirements).

---

## 10. Post the PASS comment to the PR

Only when verdict is `APPROVE`, converged, and step 9 passed. Otherwise post nothing. Include
`pr-comment-notes.md` (at most 5 bullets; every `Regression: yes` finding listed first with ID and
category) when applicable, then run:

```bash
$S/post-pass-comment.sh --ctx "$CTX" --notes-file "$CTX/pr-comment-notes.md"
```

Never edit the generated comment body by hand. Details:
[references/review-workflow.md](references/review-workflow.md#step-10--posting-the-pass-comment)
and [references/pr-comment-format.md](references/pr-comment-format.md).

---

## 11. Closing report

Report: document paths, verdict, counts by severity, all `Regression: yes` findings with category,
convergence status, inherited `prior_runs/` items, `branch check` / `commit check`, PASS comment
URL or refusal reason, current detached HEAD + `git checkout <PREV_REF>` restore command (do not
switch back automatically), and reminder not to commit `review-docs/`. Then persist state for
**both** verdicts:

```bash
$S/save-run-state.sh --ctx "$CTX" \
    --verdict <APPROVE|REQUEST_CHANGES> --findings <blocker>,<major>,<minor>,<nit> \
    --rounds <r> --converged <true|false> \
    --docs "review-docs/pr-<N>-review.<head7>.en.md" --note "<one line>"
```

Full checklist: [references/context-and-alignment.md](references/context-and-alignment.md#step-11-details--closing-report-and-save-run-statesh).

---

## 12. Mapping to the CI pipeline

See [references/ci-mapping-and-traps.md](references/ci-mapping-and-traps.md#12-mapping-to-the-ci-pipeline).

---

## 13. Common traps

Read before starting or finalizing a review:
[references/ci-mapping-and-traps.md](references/ci-mapping-and-traps.md#13-common-traps).
