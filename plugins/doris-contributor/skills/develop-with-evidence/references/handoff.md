# The handoff file

The handoff file is what development hands to the PR step: a PR description draft, plus the facts, evidence, and decisions behind it. When the environment has the project's PR description skill (such as `doris-pr-description` for Doris), that skill reads the handoff file: it takes the facts in it as given and doesn't collect them again, adds only the facts that can be known only when the PR is opened, and owns the final description and the publishing. Without such a skill, the developer can use the draft directly. So everything that skill lists for the handoff (doris-pr-description's `references/development.md`) must be established and written down during development.

Don't add verification reports, internal journals, or skill files to the repository. The handoff file lives inside the `.git` directory and never enters the codebase.

- **Location:** `$(git rev-parse --path-format=absolute --git-common-dir)/pr-handoff/<branch>.md`, where `<branch>` is the output of `git branch --show-current`. A branch name with `/` makes subdirectories, so create the directory before writing: the handoff file of the branch `feature/iceberg-views` is `pr-handoff/feature/iceberg-views.md`. Inside the `.git` directory the file is never committed. All worktrees share one `.git` directory and their files are kept apart by branch, so the file can still be found from a new session or after its worktree is deleted. When the user names another location, use that.
- **Branch:** before writing, check that HEAD is on a named branch. On a detached HEAD (for example, a worktree created straight from `upstream/master`), create a branch first or ask the user to name one. When the branch is renamed, move the handoff file to the new name too.
- **Language:** English. Talk with the developer in the user's own language as usual.
- **When:** create it when the task starts, and write stage 1's decisions into it right away; update it after re-verifying, changing code, or rebasing, and keep its `Stage` line on the stage in progress. Mark stale evidence `NOT_RUN` with the reason, rather than deleting it.
- **State, not journal:** the file says where the change stands now. When a checkpoint is superseded, rewrite its notes, plans, and self-review rather than adding a section for each checkpoint, and keep internal logs in files that the entries point to. Evidence is the exception: an entry for code that later changed stays, marked `NOT_RUN` with the reason. Write the final evidence as entries in the format of `references/evidence-entry.md`, not as prose, so that the PR step can tell what ran, on which commit, with what result. The work record and the dropped approaches are exceptions too: what was looked at and why an approach was dropped stay true after the code moves on, so keep them, one entry each.

Structure:

````markdown
# PR handoff: <branch>

Updated: <date>; code: <commit>, or <commit> plus uncommitted changes in <paths>
Stage: <the stage in progress, 1 to 6, or "delivered" when stage 6 is done>
PR type: <the type in the project's PR standard, if it has one>

## Description draft

Title: <the PR title, by the project's title rules>

<The repository's PR template, with its headings and line labels and without its guidance comments; see below.>

## Goal and decisions

- Goal: <expected behavior, contracts to keep, the change's boundary, and the observable results that mean it is done>
- Decisions: <each choice that had real alternatives, user-visible (syntax, names, defaults, configs, privileges) or internal (the layer the logic sits in, what is cached, how failure is handled): the options, the one taken and why, the trade-off it accepts, and who took it: the developer, or you, saying whether the developer reviewed it. Keep each approach that was tried and dropped, with what dropped it>
- Parts of the change: <each part the change grew into beyond its first idea, and the problem it handles>
- Reasons for non-obvious edits: <each removed check, changed constant or default, or deleted code, and why>
- Existing tests: <the closest existing tests at each layer and the gap that let the problem through; tests that assert the changed behavior and whether the diff updates them; whether CI runs the new or changed tests>

## Reader material

- Example: <the smallest input that shows the change, and its output on the code without the change and with it, copied from the runs, with the evidence entry each comes from>
- Differences for existing users: <each difference that users who upgrade and change no settings can observe: the case, before, after, how to keep the old behavior, and the evidence; or "None">
- Interface changes: <every name users type, set, or read that the change adds or changes (syntax, functions, properties, configs, session variables, privileges, error messages, output columns, plugin or SPI versions), with values and defaults; or "None">
- Terms: <each term a reviewer from another module needs, with a plain one-line definition>

## Work record

- Investigated: <each source read or experiment run that shaped the change, and what it settled: the code paths traced, specs and documents, other engines' behavior, earlier PRs and issues, probes against real systems>
- Self-review: <what the self-review checked (callers and parallel paths, contracts, errors, concurrency, compatibility, privileges, performance, the project's checklist) and what each check found>
- Not examined: <what was deliberately left out or could not be checked, and why; the questions still open>

## Evidence

<Entries in the format of references/evidence-entry.md.>

## AI involvement

- Tool: <agent and model>
- Generated: <which parts: code, tests, this draft>
- Direction: <the developer's own instructions, in order: the task as first given, the constraints or approaches they chose, the corrections after reviewing, including the proposals of yours that they rejected. Paraphrased; no agent replies, nothing private.>
````

The draft's first line is the PR title (`Title: <title>`), and the body follows the repository's PR template: keep the template's headings and line labels, and delete its guidance comments. Cover the five parts below, each in its matching place in the template, such as Problem Summary and the type's fields, Testing, and the Check List of the Doris template. When the template has no matching place, use the closest section; when the repository has no template, organize the draft by these five parts:

1. **Problem or goal:** why the change is needed.
2. **Final change and behavior:** the approach and the behavior that results, in plain words for a reviewer who doesn't know the module: define each term or use a plainer one, and show the change with the example from the reader material. Don't list files, functions, or lines one by one, and don't restate the diff.
3. **Verification:** the key commands or steps, their results, and the code version they ran on; highlight the evidence that tells right from wrong.
4. **Limitations and trade-offs:** what is unverified, performance regressions, compatibility changes, or open questions that need an answer.
5. **Pre-submission status:** `Ready`, `Partially verified: <gap>`, or `Not ready: <reason>`, as `references/stages/6-deliver.md` defines them.

The work record, with the decisions and the direction, shows reviewers how the change was developed, so that they can judge whether the work considered enough: what was looked at, which options were weighed and who chose among them, what the self-review covered, and what nobody examined. The PR step summarizes it in the AI Disclosure of the description. Write each entry when it happens, one per source, experiment, decision, or review check, and update an entry rather than adding a second one. Attribute each decision truthfully: a choice is the developer's only when they made it or reviewed it. Write it so that it can be published: name an internal document by what it is (`the design notes the developer provided`), not by its path or link.

Write the reader material while you work, not at the end: the example's old output is easiest to get while the code without the change is at hand, and each difference for existing users is clearest when you make the change that causes it. The PR step writes the description's first screen from it, for reviewers who don't know the module, so record the literal outputs and name each condition precisely.

Also put into the draft the background learned during development: how the feature being changed works today. For related PRs, write the relations known for certain from the work, such as the PR that introduced the defect, or the PRs this change depends on or builds on; don't search the code hosting platform for other PRs or issues on the same problem. Leave to the PR step only the facts that can be known only when the PR is opened, such as the line counts of the final diff, the review comments on an open PR, and the author's statement on how much of the AI-generated work they reviewed. Don't leave the other facts blank, and don't guess them. When the scope of the requirement changes, update the draft so that it doesn't still describe only the first version. Keep the full internal logs where they can be found when needed, and don't paste the whole history of repeated self-reviews into the draft.
