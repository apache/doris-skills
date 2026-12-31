# Mapping to the CI Pipeline and Common Traps

## 12. Mapping to the CI pipeline

| CI (code-review-runner.yml) | Local |
|---|---|
| `codex exec --goal` (caller-selected thread) | An explicitly selected qualified lead reviewer |
| checkout the PR head sha | `align-to-pr.sh` detaches **the current directory** to the same sha |
| `git diff BASE...HEAD` as the authoritative diff | Same, produced by `prepare-review-context.sh` |
| "PR changed while preparing" guard | The fetched sha must equal the API head sha, otherwise a re-run is required |
| `prepare_review_agents.py` collecting AGENTS.md | Same ancestor-directory algorithm, built into the script |
| Fetch existing inline threads (30 threads / 1200 chars) | Same jq |
| Text after `/review` = review focus | Free text after the PR URL → `--focus` |
| Single-file ledger with sections | A `ledger/` directory, one file per owner |
| Main risk scan → 1-3 full-review subagents + risk-focused → merge → ≤3 rounds | Same shape, four local additions: every risk item carries a premise check the main agent runs before dispatch (4.1); round 1 goes out in two waves so the ledger can deduplicate (5.1); every finding carries a category and a regression flag against the merge base, a regression in a functional / data / resource / performance category is floored at `Major`, and a downgrade needs a written rationale plus a severity-challenge agent (6); a round converges on **severity plus coverage**, not on "no new candidates at all" (7) |
| CI reviews one push in isolation | Earlier runs of the same PR are loaded from a stable state directory and read as input (2.1); documents are named by head sha and never overwritten (9) |
| `gh pr review` / Reviews API posting inline comments | **Two `review-docs/` documents (EN + ZH) with `path:line` anchors** |
| CI's review verdict is visible on the PR itself | On a qualified converged pass, one automatic `doris-repo-review/v1` comment bound to the exact commit; otherwise nothing |
| 60-minute timeout | No hard timeout, but likewise do not let one round turn into unbounded digging |

---

## 13. Common traps

- **Treating "another Minor appeared" as non-convergence.** A PR of any size yields another Minor
  for as long as you keep looking. What has to stop moving is the *verdict* - see step 7. Two runs
  in a row reporting "did not converge" while the blocking findings were settled in round 1 is a
  broken criterion, not a deep PR.
- **Discounting a regression because its trigger is narrow or its fix is one line.** Severity is
  what happens when it triggers, not how often. A per-attempt reset that a refactor dropped is a
  `functional-loss` regression whether it needs "Flight + replan + a failing retry" or not; rate it
  `Major`, or the PASS receipt will sit on top of a known behaviour change and the fix threshold of
  the team ("only Blocker/Major") will silently drop it — apache/doris#67900, 2026-09-13.
- **Filing a real behaviour change under a soft category to dodge the floor.** A metric that
  stopped being emitted is `observability`; a reset that stopped happening is `functional-loss`
  even when the only visible symptom today is a log line. The category names the consequence,
  not the file the code lives in.
- **Comparing HEAD with the target-branch tip instead of the merge base.** When `TARGET_AHEAD` is
  non-zero, `git show $BASE_SHA:<path>` shows code the PR branch has never contained; a fix that
  landed there after the PR branched off is "missing" at HEAD without the PR having removed
  anything, and a normal merge keeps it. That is not a regression and must not become a `Major`.
  Regression evidence is `git show $MERGE_BASE:<path>`; `BASE_SHA` is for the diff range and the
  receipt.
- **Dispatching a subagent on a premise you never checked.** The premise check of step 4.1 costs
  one command; skipping it costs a whole agent, and the agent comes back having proved you wrong
  rather than having reviewed anything.
- **Believing the round-1 ledger deduplicates anything.** It is empty when round 1 starts. Use the
  two waves of step 5.1, or pre-seed it.
- **Overwriting the previous run's documents.** They are untracked, so an overwrite is permanent,
  and it destroys the only record of what was already considered and dismissed. Write
  `pr-<N>-review.<head7>.*` and let the symlinks move.
- **Comparing runs by commit hash after a rebase.** A re-reviewed branch is often rebased, so
  `git log old..new` lists the whole PR again and tells you nothing. Compare content with
  `git show <old head>:<path>` before claiming a finding is newly introduced.
- **Staying inside the diff when the evidence is in a dependency.** See ground rule 4a. If a
  finding's mechanism ends in "…and the library does X", open the library.
- **The local checkout is ahead of the PR head.** `commit check: ahead:N` means there are unpushed
  commits and **they are not part of the review**. This is the easiest thing for a reader to
  misread, so state it both in the document header and in the closing report.
- **Anchoring to the wrong side.** `changed_line_ranges.txt` gives **post-change** line numbers,
  which match what a file read shows in the current directory. A pure deletion has no line on the
  new side - anchor the seam line and note `(deleted, base line N)`.
- **Switching invalidates the current directory's incremental build.** `output/`, `be/build_*`, and
  `*/target/` are all built per commit, so switching to the PR head and back usually forces a
  rebuild. Warn the user before switching.
- **Uncommitted changes are not in the diff.** `git diff BASE...HEAD` only sees committed content.
  Alignment already guarantees no dirty tracked files at switch time, but the user may have edited
  something afterwards; anything in `worktree_status.txt` must be named in the documents' "Coverage
  and Limits".
- **Subagents racing on the ledger.** One file per owner exists precisely for this; always hard-code
  each subagent's own file name in its prompt.
- **Re-raising an issue that already has a comment.** CI forbids it, and so does a local run - read
  `pr_review_threads.md` first.
- **A subagent's conclusion cannot be taken at face value.** The main agent must read the code back
  to confirm it; any "if A then B" that cannot name a concrete scenario for A is downgraded or
  dropped.
- **Do not commit `review-docs/`.** The doris repository does not ignore it, and an automatic commit
  would slip it into the PR.
- **The PASS comment is public and signed with the user's name.** Invoking this skill for a PR
  authorizes one automatic comment after a qualified converged pass. Never edit the body by hand.
- **A pass is not a human merge approval.** Repository policy may accept the receipt for its exact
  commit, but it carries no Apache sign-off. Keep the `<sub>` disclaimer.
