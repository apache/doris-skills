# Step 1 with a handoff file

In Create and Update modes, look for the handoff file before anything else: `$(git rev-parse --path-format=absolute --git-common-dir)/pr-handoff/<branch>.md`, where `<branch>` is the output of `git branch --show-current`, or the PR's `headRefName` in Update mode. A `/` in the branch name is a directory: the handoff file of the branch `feature/iceberg-views` is `pr-handoff/feature/iceberg-views.md`. Only the draft files of step 4 replace `/` with `-`. A development skill such as `develop-with-evidence` leaves the file there: a description draft in the layout of the PR template, the goal and the decisions with their alternatives, the parts of the change, the reasons for non-obvious edits, the existing tests, the reader material, the evidence, and how AI was used. If it is missing, list the directory with `find "$(git rev-parse --path-format=absolute --git-common-dir)/pr-handoff" -name '*.md'` before you conclude that there is none; when the directory holds files under other branch names, one of them may belong to this change, so ask the user. If there is no handoff file, collect the facts as step 1 in SKILL.md routes.

Follow this file even when you wrote the handoff file yourself, in this session or an earlier one: the PR step reads it as a reviewer would, not as its author.

## Its facts are the source; its draft is not the description

Take the facts in the handoff file as given, and don't collect them again: the PR type, the title, Background, the problem and the approach, `Issue Number` and `Related PR`, the parts of the change, the decisions, the answers to the type's fields (for a Bugfix, the other paths and the release branches too), the existing tests, the reader material, the documentation plan, the evidence, the pre-submission status, the work record, and the AI involvement.

Its draft is where the description starts, not what it publishes. Development writes the draft from inside the code, in the code's words, and a clean checker run on it says nothing about whether a reviewer will understand it. Step 4 writes the first screen anew by `references/write.md`, for a reviewer who doesn't know the module, from the reader material; keep the draft's facts, and change its words as freely as the reader needs. Never publish the draft as it stands because it passes the checker.

Where each part goes:

- The reader material feeds the first screen: the example and the differences for existing users go to Problem Summary, the interface changes to their field in Details, and the terms to Background.
- The decisions feed the Design field and, for a Feature without an issue, the issue.
- The parts of the change feed Problem Summary and the Change map.
- The reasons for non-obvious edits feed Notes for Reviewers.
- The existing tests feed Why existing tests missed it, What existing tests miss, and Testing. A test that asserts the changed behavior and that the diff leaves unchanged is a stop condition (step 3).
- Only entries with status `VERIFIED` are runs that Testing may state. `NOT_RUN` and `FAILED` entries are gaps for the pre-submission status, and a `FAILED` one is also a problem to show the user (step 3).
- The pre-submission status and the AI involvement feed the Check List and the AI Disclosure, and the Direction notes feed the Prompts line.
- The work record, the decisions with who took them and the approaches dropped, and the Direction notes feed the AI Disclosure's Process line: Investigated, Weighed, Checked, and Not examined.

## What the PR step still does

1. **Find the range.** Find the remote that points to `apache/doris` with `git remote -v` (called `upstream` here):

   ```bash
   git fetch upstream master
   base=$(git merge-base HEAD upstream/master)
   ```

   `<head>` below is `HEAD`. In Update mode, read the PR's current title and description (`gh pr view <N> --repo apache/doris --json title,body,headRefName,baseRefName,isDraft,url`); when its branch is not checked out here, fetch its head into a named ref (`git fetch upstream '+pull/<N>/head:refs/remotes/upstream/pr/<N>'`) and use that ref in place of `HEAD`, in the merge base too. Skip a fetch when the refs you need are already there and current.
2. **Check that the file is current.** The `Updated` line names the commit the file describes, and each evidence entry the commit it ran on. `git diff --stat <commit> <head> -- <the code and tests it covers>` shows what changed since, and also covers a rebase, after which the commit is no longer in the branch. When nothing changed, the facts hold. Otherwise the facts about the changed code are stale: treat stale evidence as `NOT_RUN` and list the stale facts for the user (step 3), who may run the checks again or update the handoff file with the development skill.
3. **Check that the file is complete.** The development skill's template has these parts: the `Updated` and `Stage` lines, the description draft, the goal and the decisions, the parts of the change, the reasons for non-obvious edits, the existing tests, the reader material (the example, the differences for existing users, the interface changes, and the terms), the work record (what was investigated, what the self-review covered, and what was not examined), the evidence as entries with a `Status`, and the AI involvement. Decisions that don't say who took them leave the Process line unable to tell reviewers how much the author decided; list them for the user. A `Stage` other than `delivered` means that development didn't finish its last stage. Evidence written as prose instead of entries counts only as far as it names the command, the commit, and the result; otherwise state it as the author's report (`references/write.md`, Testing). List the missing parts for the user (step 3), and collect what you can by item 5.
4. **Count the lines and scan the interface**, for the Change map and the Interface changes field:

   ```bash
   python3 <this-skill-dir>/scripts/diff_profile.py "$base..<head>"
   python3 <this-skill-dir>/scripts/interface_scan.py "$base..<head>"
   ```

   If the profile shows production files that no part in the handoff file accounts for, or the scan lists names that its interface changes leave out, show them to the user (step 3).
5. **Collect only what the file lacks.** For a fact the description needs that the file doesn't hold, use the file in `references/facts/` that covers it, and say in the final report which facts were collected this way. For missing reader material, take the example from the evidence or from the generated output of the tests the PR adds, and the old side of each difference for existing users from the code at `$base`.
6. **Update mode: read the review threads.** Answers already given to reviewers belong in the description; `references/facts/basics.md`, "Review threads", shows how to read them.

The author's statement on how much of the AI-generated work they reviewed comes from the user in step 6.
