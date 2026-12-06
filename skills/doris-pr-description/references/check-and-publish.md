# Steps 5 and 6: Check, show, and publish

## 5. Check the draft

```bash
python3 <this-skill-dir>/scripts/check_pr.py <draft-file> --diff "$base..<head>" [--handoff <handoff-file>]
```

`--handoff`, when there is a handoff file, lets the checker warn when the file says development didn't finish, or when it records how the work was done and the AI Disclosure has no Process line. `--diff` gives the checker the change, so that it can tell whether the diff needs a Change map and which names the change adds for users; with `--pr` it takes only the size from GitHub. The checker verifies the title format, the declared type, the sections (Background first), the type's required fields, the Change map of a large diff, the Check List lines, the Feature issue rule, leftover placeholders and guidance comments, and length. It also warns where the first screen is likely to leave reviewers guessing: no example in the Problem Summary of a Bugfix, Feature, or Enhancement; `Behavior changed: Yes` with no table of differences; a Change map that doesn't split a large diff into parts; build and lint runs listed as tests; and names from `scripts/interface_scan.py` that the description never mentions. It ignores HTML comments when it judges whether a section is empty, since GitHub doesn't show them. Fix every error and run it again; treat warnings as prompts to reconsider. A draft with `TODO(author)` is reported as not ready, which is expected in Rewrite mode and for the issue TODO of step 4. The checker can't judge content, so before showing the draft, re-read it against the type's "What reviewers check" list, and do the cold read below.

### The cold read

Only a reader can tell whether the description is understood, and its author is the one reader who can't: they know what it means to say. Give a subagent that shares none of this session's context the title and the description and nothing else, and this brief:

> You are an Apache Doris committer who doesn't work on the module this PR changes. Read only the title and description below. Don't use any tools, and say "the description doesn't say" wherever it doesn't. Answer:
> 1. In 3 to 5 sentences of your own, what does this PR change?
> 2. One concrete case whose behavior differs before and after this PR, with both results; or what is missing to build one.
> 3. A user upgrades and changes no settings: what behaves differently for them?
> 4. Every name that users type, set, or read and that the PR adds or changes, with its default.
> 5. Each term or sentence you had to guess at, with your guess.
> 6. For questions 1 to 3, how sure you are, from 1 to 5.

Compare the answers with the facts: the handoff file, the diff, and the interface scan. An answer that is wrong, says the description doesn't say, or comes with less than 4 for sureness marks what the first screen fails to tell; a name missing from answer 4 marks a gap in Interface changes; and a guessed term needs a definition or plainer words (`references/write.md`, Plain words). Fix the draft, run the checker again, and repeat the cold read with a new subagent, at most twice more. Step 6 reports what the last read still got wrong or had to guess.

Do the cold read for every Feature and Enhancement, every PR with `Behavior changed: Yes`, and every diff of more than about 300 changed lines; for other PRs it is optional. Any model will do, and a fast one is closer to a reviewer skimming. Without subagents, answer the questions yourself from the draft alone, before you look at the code again, and tell the user in step 6 that the read was not independent.

## 6. Show, then publish

Show the title and description, and the issue draft for a Feature without an issue, followed by a short list of what the user should know: the remaining TODOs, with the `confirm` TODOs and the problems that no field asks about listed apart; statements you inferred but could not verify; what the last cold read still got wrong or had to guess; evidence or other facts in the handoff file that have gone stale, parts of it that are missing, production files that none of its parts accounts for, and the facts collected because it lacked them; facts from the original description that you changed or dropped; later changes that the description leaves out; and, when there is a `Prompts` or `Process` line, that it summarizes the user's own messages or the development record and will be public. In Create and Update modes, ask in the same message for confirmation and for what the AI Disclosure needs from the user: how much of any AI-generated code they reviewed; whether each decision that the record attributes to the agent was one they reviewed; and, if the code was written outside this conversation and the handoff file records no direction or work record, whether they want to describe their prompts and how the work was done. When the pre-submission status is `Not ready`, say so, and open the PR as a Draft if the user still wants it opened. Rewrite mode ends with this report.

Publish only after the user confirms, or when their request already said to publish without review:

```bash
# Feature without an issue: create the issue first; then replace the Issue Number TODO in the
# draft with close #<N>, add the number wherever the description names the issue, and run the
# checker again
tail -n +3 <issue-file> > <issue-body-file>  # the issue body without the Title line
gh issue create --repo apache/doris --title "<issue title>" --body-file <issue-body-file>

tail -n +3 <draft-file> > <body-file>        # the description without the Title line

# Create: push to the user's fork, then open the PR against apache/doris
# (add --draft for Other, or when the pre-submission status is Not ready)
git push -u <fork-remote> HEAD
gh pr create --repo apache/doris --base master --head <fork-owner>:<branch> \
  --title "<title>" --body-file <body-file>

# Update: only the user's own PR, or one they explicitly ask you to edit
gh pr edit <N> --repo apache/doris --title "<title>" --body-file <body-file>
```

## Check mode

Run `python3 <this-skill-dir>/scripts/check_pr.py --pr <N>`, adding `--diff "$base..upstream/pr/<N>"` when the PR's head is fetched (`references/facts/basics.md`); do the cold read on the description as it stands; read the description against the type's "What reviewers check" list; and report all three. Check mode changes nothing on GitHub.
