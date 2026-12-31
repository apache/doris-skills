# Context, Alignment, and Closing State

Detailed reference for `SKILL.md` setup, steps 1–2.1, and step 11.

## Scripts and References Inventory

| File | Purpose |
|---|---|
| `scripts/align-to-pr.sh` | Resolve the PR, diagnose how the current directory relates to it, align it to the PR head |
| `scripts/prepare-review-context.sh` | Produce the authoritative diff, new-side line ranges, required AGENTS.md list, existing comments, ledger skeleton |
| `scripts/coverage-report.sh` | Mechanical check of which changed files no ledger file has mentioned yet |
| `scripts/verify-review-docs.py` | Validate commit, anchors, EN/ZH agreement, verdict, findings, per-finding category and regression flag with the category-aware `Major` floor, rounds, and convergence |
| `scripts/record-review-runtime.sh` | Record the qualified reviewer model, effort, and exact commit |
| `scripts/review-runtime-policy.sh` | The exact model and effort allowlist for a pipeline-equivalent review |
| `scripts/post-pass-comment.sh` | Render and post the machine-readable PASS comment; refuses everything that is not a converged pass free of floored regressions, and refuses to leave any other regression undisclosed |
| `scripts/save-run-state.sh` | Persist this run's merged ledger under the stable per-PR state directory, so the next review inherits its dismissals |
| `references/context-and-alignment.md` | Full scripts table, alignment behavior, `$CTX` outputs, `prior_runs/` layout, and closing state details |
| `references/review-workflow.md` | Detailed rules for premise checks, subagent waves, ledger merging, regression floors, convergence, prepared CI summary, documents, and PASS posting |
| `references/ci-mapping-and-traps.md` | Mapping to `code-review-runner.yml` and common review traps |
| `references/prompts.md` | CI-derived subagent prompt templates with local review rules |
| `references/doc-templates.md` | Templates for both documents, anchor format, verdict rule |
| `references/pr-comment-format.md` | The `doris-repo-review/v1` comment schema, field meanings, and how a program reads it back |
| `references/qualified-runtime.md` | How to select or delegate to a qualified lead and coverage reviewers |

Requirements: `git`, an authenticated `gh` CLI, `jq`, and `python3`. The clone must have full
history (`git fetch --unshallow` on a shallow one), because the authoritative diff is a three-dot
diff from the merge base.

---

## Step 1 Details — `align-to-pr.sh`

`align-to-pr.sh` does four things, **all of them against the current worktree only**:

1. **Resolve the PR**: a URL, `owner/repo#N`, or a bare number are all accepted; `gh api` supplies
   title, state, head ref/repo/sha, and base ref/sha.
2. **Diagnose consistency** (the two checks the user explicitly wants):
   - `branch check`: is the current branch the PR's head branch?
   - `commit check`: `same` / `ahead:N` / `behind:N` / `diverged:a/b` / `unrelated`
   **Relay both lines to the user verbatim.** In particular `ahead:N` means there are local commits
   that were never pushed, and **they are not part of the review**.
3. **Fetch the PR head**: `git fetch <upstream> +refs/pull/N/head:refs/doris-review/pr-N`. It goes
   through `refs/pull/*`, so a fork PR needs no extra remote. The fetched sha must equal the head
   sha from the API; if it does not, the PR was pushed to while the context was being prepared -
   the script re-reads the API once and errors out asking for a re-run if it still differs (this
   mirrors CI's "PR changed while review context was being prepared" guard).
4. **Align the current directory**:

   | State of the current directory | Action |
   |---|---|
   | HEAD already equals the PR head | `ALIGN_MODE=already`, nothing to do |
   | Clean | `git checkout --detach <PR head>`, `ALIGN_MODE=switched` |
   | Modified tracked files / a rebase, merge, or cherry-pick in progress | `ALIGN_MODE=blocked`, **refuse and exit** |

   "Clean" means **no modified tracked files**. Untracked files do not count (`git checkout` never
   deletes them, and refuses outright when it would overwrite one), so an untracked directory such
   as `review-docs/` does not affect the verdict and survives the switch.

**What to do when BLOCKED**: relay the dirty-file list the script printed, then ask the user to
pick - (a) commit it themselves, (b) stash it themselves, or (c) start over in a different
directory. **Do not perform any of those for them**; once they have chosen and acted, re-run this
skill. To see the diagnosis without changing anything, use `--check` (it still prints the full
branch check / commit check before reporting BLOCKED).

Once aligned, `$CTX/align.env` supplies `WORKDIR` (= the current directory), `DOCS_ROOT`
(= `WORKDIR`), `PR_HEAD_SHA` / `PR_BASE_SHA`, `PREV_REF` (the restore point),
`BRANCH_MATCHES_PR`, and `LOCAL_VS_PR`.

---

## Step 2 Details — `prepare-review-context.sh`

`--align` carries over `WORKDIR`, the PR number, the upstream repo, and the PR base sha, and
verifies the checkout really is parked on the PR head (if it is not, the script errors out and
asks you to redo step 1). `--fresh` wipes and rebuilds everything including the ledger; without it
the ledger is preserved so a multi-round run can continue. Whatever free text the user typed after
the PR URL on the command line is the `--focus` value.

Output (under `$CTX`):

| File | Contents |
|---|---|
| `meta.env` | PR info, `BASE_SHA` / `HEAD_SHA` / `MERGE_BASE`, `TARGET_AHEAD` (target-branch commits since the merge base), diff range, `DOCS_ROOT`, `ALIGN_MODE`, date, dirty-file count |
| `pr.diff` / `pr_changed_files.txt` / `pr_changed_files_status.txt` | The authoritative diff and change list |
| `changed_line_ranges.txt` / `.tsv` | **New-side (post-change) line ranges** - the source for anchors |
| `pr_commits.txt` / `pr_diffstat.txt` | Commit list and change size |
| `pr_review_threads.md` | Existing inline comments (at most 30 threads, each body truncated at 1200 chars) |
| `required_agents.txt` / `required_agents_prompt.txt` | Required AGENTS.md files, derived from the changed files' ancestor directories |
| `review_focus.txt` | The user's focus points |
| `worktree_status.txt` | Uncommitted changes in the review tree (**out of review scope**; call them out in the documents) |
| `ledger/` | Shared-ledger skeleton |
| `coverage_checklist.tsv` | One row per changed file, for the mechanical coverage report of step 6a |
| `prior_runs/` | What earlier reviews of **this same PR** concluded - see below |

If `BASE_SOURCE` is not `PR base sha (matches CI)`, the baseline differs from CI's and the
documents must say so. Two different "before" commits come out of this step and they are not
interchangeable: `BASE_SHA` is the target-branch tip the diff was cut against and the commit the
PASS receipt binds to; `MERGE_BASE` is where the PR actually branched off, and it is the only
correct answer to "what did this code do before the PR" (steps 4.1 and 6). When `TARGET_AHEAD`
is non-zero the two differ, and the script says so.

Record the qualified runtime selected in step 0 before reading source:

```bash
$S/record-review-runtime.sh --ctx "$CTX" --model "<exact model>" --effort "<exact effort>"
```

If it refuses the runtime, continue with local documents only and do not post a pipeline-equivalent
PASS comment.

---

## Step 2.1 Details — Prior Runs (`prior_runs/`)

A PR is usually reviewed more than once - the author pushes, you re-run. Each run used to start
from zero, re-deriving the same dismissals and re-reading the same files, and none of it survived.
That is the single largest source of wasted budget, and it is why "why did the last review not
find this?" used to be unanswerable.

`prepare-review-context.sh` therefore keeps every run's merged ledger under a **stable per-PR
state directory**, outside the session scratchpad and outside the repository:

```
${DORIS_REVIEW_STATE:-${XDG_CACHE_HOME:-$HOME/.cache}/doris-repo-review}/<owner>-<repo>/pr-<N>/
    runs/<head7>/main-merged.md      one per reviewed head
    runs/<head7>/meta.env
    index.tsv                        head sha, date, verdict, finding counts
```

and copies whatever it finds into `$CTX/prior_runs/`. **Read it as part of step 3**, right after
`pr_review_threads.md`, and treat it exactly the way you treat an existing review thread:

- Its **"Considered and Dismissed" table is the expensive part.** A dismissal that still holds does
  not need re-deriving; carry it forward into this run's table with its original evidence and a
  note that it was re-confirmed (or say why it no longer holds). Only re-derive a dismissal whose
  premise the new head could have changed.
- Its accepted findings tell you what the author has already been told. One that is now fixed is
  worth one line in the closing report ("fixed at this head"), not a finding.
- **If a prior run reviewed a different head, say so and check what moved.** The branch may have
  been rebased, so comparing by commit hash is unsafe: compare content
  (`git show <old head>:<path>`) before claiming a finding is new.

An empty `prior_runs/` means this is the first review of this PR - not that nothing was ever
reviewed. Say which it is in "Coverage and Limits".

---

## Step 11 Details — Closing Report and `save-run-state.sh`

Tell the user:

1. The paths of both documents, the verdict (REQUEST_CHANGES / APPROVE), the finding count per
   severity, every finding flagged `Regression: yes` with its category (these are the behaviour
   changes the PR body never declared; the author should declare or fix them), and whether the
   rounds converged in the sense of step 7 - "the verdict was settled at round N" if they did, and
   which condition failed if they did not. A run that ended with only Minor/Nit still arriving
   **converged**; do not report it as a failure.
1a. **What this run inherited**, when `prior_runs/` was not empty: which heads were reviewed
   before, how many of their dismissals were carried forward, and which of their accepted findings
   are fixed at this head. If no prior run existed, say that this is the first review of this PR.
2. The `branch check` / `commit check` results - especially `ahead:N` (unpushed commits that were
   not reviewed).
3. **What happened to the PASS comment**: the URL when one was posted or updated, or the reason
   nothing was posted (REQUEST_CHANGES, non-convergence, unqualified runtime, an undisclosed
   regression, or moved PR head).
4. **Where the current directory now stands**: with `ALIGN_MODE=switched` it is detached on the PR
   head, and `git checkout <PREV_REF>` restores it. **Do not switch back automatically** - the user
   may still want to read the code.
5. `review-docs/` **is not gitignored in the doris repository**, so **do not commit it
   automatically**; leave that to the user.
6. **Save the run state before you finish** - this is what makes the next review cheaper and makes
   this one auditable:

   ```bash
   $S/save-run-state.sh --ctx "$CTX" \
       --verdict REQUEST_CHANGES --findings <blocker>,<major>,<minor>,<nit> \
       --rounds <r> --converged <true|false> \
       --docs "review-docs/pr-<N>-review.<head7>.en.md" --note "<one line: the headline finding>"
   ```

   It runs for **both** verdicts - a REQUEST_CHANGES review has just as much to hand forward as a
   pass, and rather more. Tell the user where it was saved and print the per-PR history it echoes,
   so the sequence of reviews of this PR is visible in one place.
