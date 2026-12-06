# Step 4: Write the draft

## What the first screen must do

The first screen is what reviewers read before they decide whether and how to review: the title, Background, Problem Summary, and the Change map that opens Details. Write it for a Doris committer who doesn't know this module. After reading it, without opening the diff, they must be able to answer three questions. Each answer has a fixed place, so that reviewers find it where they look, and so that the checker and the cold read (step 5) can tell when one is missing:

1. **What does the PR change?** Problem Summary says it in plain words, and shows it with one concrete example (below).
2. **What changes for existing users?** Problem Summary says it in one sentence; when users who upgrade and change no settings can observe any difference, a table lists each one (below).
3. **Why is the diff this size?** When the diff is larger than the change suggests, Problem Summary says why in a sentence, and the Change map shows where the lines go.

Everything below the first screen is reference that reviewers consult while they read the code.

### The example

A reviewer who doesn't know the module gets the point from a real case faster than from any description of it. Show the smallest case that shows the change, and what it gives before and after the change:

- for a bug, the shortest statement that triggers it, and its wrong result, error, or log line;
- for a new or changed behavior, the statement or setting as users will write it, and what it gives;
- for a slowdown, the query and its time.

Put statements in a fenced block, with long ones folded so that no line scrolls sideways, and the results in a table, such as `| | Before | After |` or one row per case. Copy every output from a run: the handoff file's example material or evidence, a test's failure message or generated `.out` file, or a run on the code without the change. Cut only what is the same on both sides, and say that you did; never write what you expect a statement to print. When the case needs more than a few lines of setup, such as tables to create and data to load, put the setup in the issue (`references/issue.md`), and show only the statements and their results here, with a pointer to the setup. Leave the example out only when nothing can be shown, as in most refactors and CI changes; never make one up.

### Differences for existing users

When users who upgrade and change no settings can observe any difference, list every one in a table right after the example:

| Case | Before | After | To keep the old behavior |
|---|---|---|---|
| `<the condition that selects the users or objects>` | `<what they got>` | `<what they get now>` | `<the setting, or None>` |

Count the intended change too when it changes what existing users already get, such as a new default; and count new errors, rejected statements, tightened privileges, and changed output. Write the Case as precisely as the code decides it, such as `views that store only Spark SQL` or `users with SELECT on the view but not on its tables`. Take each cell from a run or from the code on both sides of the change, and check the old side in the base commit rather than from memory. These rows are what `Behavior changed: Yes` in the Check List stands for; the `Behavior change` field (an Enhancement's `Before and after`) then holds only what the table leaves out. When existing users see nothing different, Problem Summary says so in one sentence, such as `off by default, and with it off nothing changes`, and there is no table.

## Plain words

Reviewers pay for each thing they have to decode, not for each word, and many of them read English as a second language.

- **Define a term the first time you use it**, in a few words, or replace it with what it does. A term is anything a committer from another module may not know: a class or method name, a concept from a spec (`SQL representation`), or a name the code uses internally (`mirror text`, `statement snapshot`). Background defines the terms of the feature; Problem Summary should need no others. Name a class in the first screen only when the reader needs it to find their way.
- **Show a real instance rather than a definition.** When the change centers on a data structure, a file, or a message, such as a view's metadata, a manifest, or a profile, show a trimmed real instance of it, about ten lines in a fenced block, instead of listing its parts.
- **One idea per sentence, with a verb that does the work**: `Doris now runs the view's Doris SQL` rather than `This change selects Doris SQL deterministically`.
- **Never meet a length limit by squeezing.** When the text is over its limit, cut repetition, what the diff shows, and side issues; don't turn sentences into strings of terms.

## The draft file

Write the title and description by the rules below and the type's file, `references/types/<file>.md`, with its example in `references/examples/<file>.md`, and save them as a draft file:

- Name it `pr-<number>.md` for an existing PR, or `pr-<branch>.md` for a new one, with any `/` in the branch name replaced by `-`, here and in the issue draft below.
- Save it in the directory the user names; otherwise in a temporary directory outside the repository, so it can't be committed by accident.
- Line 1 is `Title: <title>`, line 2 is blank, and the description follows.

With a handoff file, start from its draft and keep its facts, but write the first screen anew from its reader material, as `references/handoff-intake.md` says: the draft was written from inside the code, and this step writes for the reviewer.

For a Feature without an issue (none in the handoff file, the commits, the branch name, or the PR's linked issues), also draft the issue as `issue-<branch>.md`, or `issue-<number>.md` for an existing PR, beside the PR draft and in the same format (line 1 `Title: <title>`, a blank line, the body), by `references/issue.md`, from the handoff file and the code. Until the issue exists, write `Issue Number: TODO(author): the issue in issue-<branch>.md`; step 6 creates the issue and puts in its number. This holds in Create and Update modes; Rewrite mode writes only the TODO.

## Title

`[<tag>](<scope>) <Summary>`. The repository's title check requires the `[type](scope)` prefix.

- **tag**: the type's tag: `fix` for Bugfix, `opt` for Performance, `feature` for Feature, `improvement` for Enhancement, `refactor` for Refactor, `test` for Test, `chore` for Build/CI/Chore, `deps` for Release/Dependency, and `other` for Other; a Revert takes the title in the last item. It must agree with `PR Type`.
- **scope**: lowercase. Name the area whose behavior changes, a module or feature such as `nereids`, `iceberg`, `load`, `storage`, `inverted index`, `datatype`, `regression`, or `thirdparty`, even when the code sits in a shared layer (an Iceberg-only change spread over several FE packages is `iceberg`). Use `cloud` for a change that matters only in cloud mode, the process (`fe`, `be`) for a change that spans several areas, and `build` or `ci` for build and CI work. For the spelling, follow earlier PRs in the same area: `git log --format=%s -20 -- <main path>`. When updating or rewriting a PR, keep the author's scope if it fits these rules.
- **Summary**: imperative mood, specific, under about 80 characters, no trailing period. Name what changes for users or developers, not the implementation.
- **Revert**: keep GitHub's default `Revert "<original title>"`. If the original title has no `[type](scope)` prefix, use `[revert](<scope>) Revert "<original title>"` so that the title check passes.

| Good | Bad | Problem |
|---|---|---|
| `[fix](iceberg) Fix NULL partition values after partition spec evolution` | `[fix](fe) Fix bug` | Says nothing about the change |
| `[opt](be) Use a bitmap for IN predicates on dense integer constants` | `[opt](be) Optimize in predicate` | Which optimization? |
| `[test](regression) Fix flaky test_routine_load_restart` | `[fix](test) Fix case` | The tag doesn't match the type, and it is vague |
| `[feature](iceberg) Support reading row lineage columns of Iceberg v3 tables` | `[Feature](Iceberg) support iceberg v3.` | Not lowercase, not specific, trailing period |

## Description

The description follows the repository's PR template, `.github/PULL_REQUEST_TEMPLATE.md`, which `develop-with-evidence` also drafts in. Read it from the checkout, keep its headings and line labels, and delete its guidance comments. Below is the same layout with each placeholder explained; the checker enforces it. If the checkout's template differs from it, as an older checkout with the old template does, follow the layout below and tell the user.

```markdown
### Background

<How the feature or module works today, in plain words, for a reviewer who doesn't know it.>

### What problem does this PR solve?

Issue Number: close #<issue> | #<issue> | None
Related PR: #<pr> (<relation>) | None
PR Type: <type from the table>

Problem Summary:

<The problem or need, who is affected, and the approach, in two to five sentences.>

<The example: the statements in a fenced block, their results in a table.>

<The differences for existing users, as a table, when there are any.>

### Details

- **Change map:** <for a diff of more than about 300 lines: where the lines go>
- **<Field>:** <answer>

### Testing

- <test, suite, or command>: <what it shows>

### Notes for Reviewers

- <optional>

### Release note

<None, or one user-facing paragraph>

### Check List (For Author)

- Behavior changed: No | Yes (see Problem Summary)
- Does this need documentation: No | Yes (<doris-website PR or plan>)
- Pre-submission status: Ready | Partially verified: <what is not verified> | Not ready: <why>

### AI Disclosure

- Tool: <agent and model>
- Generated: <which parts>
- Human review: <what the author says they reviewed>
- Process: <when an agent wrote code or tests: how the work was done>
  - Investigated: <the sources and experiments that shaped the change>
  - Weighed: <the decisions with real alternatives, and who took each>
  - Checked: <what the self-review covered>
  - Not examined: <what nobody looked at, and why>
- Prompts: <optional: how the author directed the agent>
```

- **Background** opens every description, whatever the type. It gives a reviewer who doesn't know this part of Doris the context to follow the rest: what the feature or module is for, how the part that the change touches works today, and the terms the description uses (an `@incr` query, a delete-sign row, an SNII position window), each defined in plain words. Write two to four plain sentences, at most about 100 words, as you would explain it to a colleague from another module; a trimmed real instance in a fenced block (Plain words) doesn't count toward the limit. Leave the problem and the fix to Problem Summary, and don't walk through code; name a class only when the reader needs it to find their way. When there is a user doc for the feature, link it. The type file says what Background covers for that type.
- **Header lines.** `Issue Number` is `close #N` when the PR resolves the issue, `#N` when it only relates to it, and `None` when there is no issue (never for a Feature). `Related PR` lists each PR a reviewer should know about as `#N (relation)`, separated by commas. Typical relations: introduced the bug, introduced the behavior this PR changes, builds on, depends on, conflicts with, follow-up to, supersedes, earlier attempt, reverted, alternative fix, same fix elsewhere, same change on `<branch>`, tested together with. Take them from the handoff file or the material that step 1 names, without searching GitHub for other PRs on the same problem, and write `None` when none is known. `PR Type` is one of `Bugfix`, `Performance`, `Feature`, `Enhancement`, `Refactor`, `Test`, `Build/CI/Chore`, `Revert`, `Release/Dependency`, and `Other`, spelled as here.
- **Problem Summary** is the abstract, and many reviewers decide from it alone whether and how closely to review: two to five sentences, at most about 120 words, followed by the example and the table of differences, which don't count toward the length. Background has given the context, so start from the problem, and cover, in this order:
  1. The problem or need, and who has it.
  2. What the PR does about it, as users see it, with the property that the rest of the design depends on. For a switch or config, that is where it is set, whether it can change at runtime, and its default: `an FE config that can only be changed in fe.conf with a restart, so ADMIN cannot turn it off at runtime`. When the change itself is in another repository, say where it is and what this diff does with it: `the fix is in the ORC library (apache/doris-thirdparty#431); this PR moves contrib/apache-orc to it and adds tests`.
  3. When the diff is larger than sentence 2 suggests, why: what else the change had to handle, or that most of it is tests. Reviewers hold the summary against the size that GitHub shows, and a one-line switch next to 600 lines of code makes them suspect unrelated changes until they read the reason: `locking enable_audit_plugin alone is not enough: twelve other parameters can also skip statements, lose events, or cut the recorded text, so while the switch is on none of them can be set weaker than its default, and enforcing that is most of the code`.
  4. What existing users see after an upgrade if they change nothing, unless the type already makes it plain, as a bug fix does: `off by default, and with it off nothing changes`, or a sentence that leads into the table of differences.

  Then the example and the table of differences, by the first section of this file. A side change, such as a small fix found on the way, gets a clause at most; its own field says the rest. Details go in fields.
- **Details** holds the type's fields as `- **Field:** answer`, in the order of the type file, after the Change map when there is one. Required fields always appear; conditional fields appear only when they apply. Most answers are one to three sentences. `None` is a valid answer when it is true; padding is not.
- **Change map** opens Details, in any type, when the diff has more than about 300 changed lines. It tells reviewers where the lines go, so that they can size the review and see that nothing in it is unrelated. Take the numbers from `scripts/diff_profile.py` (step 1) rather than counting:
  - First the split: the added and deleted lines of production code, tests, generated files such as regression `.out` files, and docs. Tests reassure reviewers rather than burden them, so when they outweigh the code, say so: a 1,000-line PR that is 900 lines of tests is a small review.
  - Then, when the production code has more than one part, the parts as a numbered list or a small table, in the order to read them: what each handles and why the change needs it, its size, and its main classes. Group by the problem a part handles, not by file or module; a file can serve two parts, and sizes may be approximate. Name each refactor or side fix the diff carries, so that nothing in it looks unrelated, and when each part is a commit, say so, since reviewers can then read commit by commit. In a Refactor, mark each part as a move or a logic change.
  - A submodule pointer is one line of the split but stands for the submodule's change: give the range it moves, the commits it carries, the size of their diff, and the part to review. When Details has no Change map, as for a small diff, say this in Notes for Reviewers.

  Keep it to about 200 words, one line per part. The reasons for single edits go in Notes for Reviewers, and a file-by-file walkthrough is still out (Writing rules).
- **Interface changes** lists every name that users type, set, or read and that the PR adds or changes. A Feature always has this field, and any other type adds it when there is such a name. Write a table with one row per name:

  | Kind | Name | Values and default | Notes |
  |---|---|---|---|

  Kind is one of: syntax, function, catalog or table property, FE or BE config, session variable, privilege, error, output (a column of SHOW, EXPLAIN, a system table, or a profile), or plugin API. Notes says what the name does, in a few words, and whether it can change at runtime. Start from `scripts/interface_scan.py` on the range, and account for every candidate it lists: as a row, or by leaving it out when it is internal. Then add what the scan can't see, such as a changed default value or a changed result. An error row quotes the message as users see it; when one condition reaches several messages, one row can cover them. A Feature's `Usage` shows the names at work, and its `Default behavior` points here for the values.
- **Testing** says what was run, what it shows, and where it ran (locally or in CI) when that is known, naming the test files or suites. Don't guess where a test ran, and leave out lint, format, and build-only checks, which CI runs anyway; the checker warns when it finds them. Attribute runs that only the author reports, in the description or in commit messages, to the author (`The author reports 54 passing BE tests on an ASAN build`), and name the commit when the run predates later commits. `VERIFIED` runs in the handoff file count as test output: state them as run, and say where and, when it is not the head, on which commit. When that commit is no longer in the branch, as after a rebase, say the run predates the rebase instead of giving a hash that reviewers can't find. Benchmark numbers name the revision they were measured on in the same way. The type file says what the tests must prove.
- **Notes for Reviewers** is optional. Use it for diffs over about 200 changed lines or across modules, and whenever a reviewer needs something outside the diff, such as an open PR that changes the same code or the change behind a submodule bump: the reason for each non-obvious edit (a removed check, a changed constant or default, deleted code), what the author is unsure about, and where to start reading when Details has no Change map. "Why this line?" is one of the most common review questions, and usually only the author knows the answer; giving it here saves a review round. Omit the section when there is nothing to say.
- **Release note** is one paragraph for users: what they will notice and, for behavior changes, the old behavior, the new one, and how to keep the old one. Compare with the latest release, not with `master`: when `master` has replaced the code a release runs, describe what users upgrading from that release will see. Write `None` when no user of a release, past or upcoming, will see a difference: refactors, tests, CI, fixes for bugs that exist only on `master` or a feature branch, reverts of unreleased changes, and optimizations whose gain has not been measured. A change to a feature that no release has shipped yet needs a note only when it adds something users set or see on its own, such as a config or session variable. Leave out PR links and author names.
- **Check List (For Author).** `Behavior changed` is `Yes` when users or clients can observe a difference other than what the PR sets out to do (the fixed bug, a new capability seen only by those who use it, a speedup): other results, errors or messages, defaults, EXPLAIN, SHOW, or profile output that tools may parse, new ways to fail, or anything that changes after an upgrade for users who change nothing. A new config or session variable that changes nothing at its default is part of the new capability, even though it appears in `SHOW VARIABLES` or among the configs. The resource cost of an optimization belongs in Applicability and cost, not here. When it is `Yes`, the table of differences in Problem Summary shows each difference, and a `Behavior change` field in Details, which any type may add, holds only what the table can't; in an Enhancement, Before and after takes that role. User documentation lives in `apache/doris-website`; link the docs PR or state the plan.
- **Pre-submission status** tells reviewers how far the author verified the change before asking for review, so that they can compare it with what CI and their own review find. `Ready`: the evidence in Testing covers the PR's key claims on the current head, and no known problem is open. `Partially verified: <what is not verified>`: a needed verification has not run, ran only in part, or ran on a commit that later changes affect. `Not ready: <why>`: a known problem is unresolved or a needed check fails; open such a PR as a Draft. Take it from the handoff file when there is one, after checking it against the head, and update it whenever the description is updated for new commits. Rewrite mode judges it as `references/rewrite.md` says.
- **AI Disclosure** names the tool and model, and which parts were generated: code, tests, this description. When different tools or models wrote different parts, name each with its part, separated by semicolons. In Create and Update modes, the handoff file's AI involvement says which tool generated which parts. Fill `Human review` only with what the author states, and never assess it yourself. Write `not stated` for anything the author has not said, rather than a TODO. Rewrite mode follows `references/rewrite.md`.
- **Process** tells reviewers how the work was done, so that they can judge whether it considered enough, and where to look harder. Write it whenever an agent wrote any of the code or tests, from the development record: the handoff file's work record, its decisions, and its Direction notes, or this conversation if the change was developed in it. It has four sub-items, each one to three sentences:
  - **Investigated**: the sources read and the experiments run that shaped the change, and what each settled: the code paths traced, a spec or design document, another engine's behavior, an earlier PR, a probe against a real system.
  - **Weighed**: each decision that had real alternatives, with the option taken and who took it: the author, or the agent, saying whether the author reviewed it. Name each approach that was tried and dropped, and what dropped it. When Design already gives the reasons, name the decisions and point there.
  - **Checked**: what the self-review covered, such as callers and parallel paths, compatibility, privileges, or the code-review checklist, and what it found.
  - **Not examined**: what nobody looked at or could check, and why. Write `Nothing recorded` only when the record says so; this item is how reviewers learn where the work stopped.

  Keep it to about 150 words, and leave to Testing what ran. Take every statement from the record; never reconstruct the process from the code or the diff, since a process that wasn't recorded isn't known. When there is no record, omit the line, and in Create and Update modes ask the author in step 6 whether they want to describe the process. Name an internal document by what it is, such as `the design notes the author provided`, not by its path or link (Keep it public). Rewrite mode omits the line unless the original description has it.
- **Prompts** is optional. It tells reviewers how the author had the agent develop the PR: the task as first given, the constraints or approach the author chose, and the corrections made after reviewing the agent's work. A reviewer learns which decisions were the author's and what the agent was asked to do, context the code cannot show. Write it only from the author's own messages: this conversation, if the change was developed in it; the Direction notes in the handoff file, which paraphrase the author's instructions during development; or prompts or a session transcript the author gives you. Paraphrase in English, in order, in one to three sentences or a numbered list of up to five items, about 80 words at most. Leave out the agent's replies and plans, routine requests such as asking for this description, and anything private (see Keep it public). When the prompts are not available, as in Rewrite mode unless the original description includes them, omit the line instead of writing `not stated`; never reconstruct prompts from the code.

## Issues

- **Feature**: an issue is required. It holds the use case and the proposed design; link it with `close #N` or `#N`. When there is none, Create and Update modes draft one that describes the approach as built (the draft file, above) and open it before the PR; design discussion can continue there.
- **Every other type**: an issue is optional. A required field may be answered in the PR or in the linked issue. When the issue already answers it, write a one-line summary with a pointer (`Always reproducible; reproduction SQL in #12345`) instead of copying it. Keep the field label in the PR either way, so that reviewers and the triage bot find every answer in one place. Point to the issue only after reading it and confirming the answer is there, in words a reviewer can follow.

## Writing rules

- **Write the first screen first.** It is where reviewers decide, and the first section of this file says what it must answer and where. Everything below it is reference that reviewers consult while reading the code, so lead each later field with its conclusion.
- **Say what the diff cannot show**: the reason, the alternatives, the risk, what was tested, and what is not covered. Don't restate the diff: no file-by-file walkthrough, no list of functions touched, no "Changes" section. The Change map and Interface changes are not restatements: the first groups the diff by purpose and gives the sizes, and the second gathers the names that the diff scatters over many files.
- **Be specific.** Name the config, function, SQL, error message, version, or number, and define each term a reader from another module may not know (Plain words). On their own, "improve", "optimize", "some issues", and "edge cases" say nothing.
- **Keep it short.** Reviewers read every line you add. The checker counts the prose, leaving out Background and the Change map (which have their own limits), the header lines, tables, code blocks, the Check List, the AI Disclosure, and `TODO(author)` markers, and warns above 500 words (900 for a Feature). When it warns, cut what the diff already shows, lists of files and functions, and anything said twice. Keep what reviewers can't get elsewhere: the reason, the risks, the numbers, the example, the definitions, and what is not covered. If nothing of the first kind is left, keep the length; the warning is a prompt, not a limit. Never shorten by squeezing sentences into terms (Plain words).
- **State only what you can trace** to the diff, the commits, the handoff file, the issue, test output, or the user. Never invent numbers, frequencies, test runs, CVE IDs, affected branches, or other people's agreement. List only tests that actually ran, and say where; if a test was added but not run, say whether a CI pipeline will run it, which `references/facts/existing-tests.md` shows how to check.
- **Write in English**, in plain sentences. Put identifiers in backticks, and SQL or configs in fenced blocks. No emoji, no headings beyond the template, and don't open a section with "This PR".
- **Keep it public.** The description becomes the squash commit message, so leave out internal tracker IDs such as JIRA keys, private links, and customer names.
- **Mention people deliberately.** `@login` notifies them; use it where needed, such as telling the original author about a revert.
