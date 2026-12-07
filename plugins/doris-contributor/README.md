# Apache Doris Contributor Plugin

Antigravity plugin packaging the contributor-side workflows from [`apache/doris-skills`](https://github.com/apache/doris-skills) for working in an `apache/doris` source checkout.

## Bundled Skills

- `develop-with-evidence`: Six-stage development workflow (`scope -> implement -> verify -> self-review -> evidence -> deliver`) leaving an English PR handoff file.
- `doris-pr-description`: Drafts, rewrites, and validates PR titles and descriptions against the Apache Doris PR standard.
- `doris-repo-review`: Read-only, local CI-style PR reviewer for an `apache/doris` clone.

## Install

```bash
agy plugin install https://github.com/apache/doris-skills/tree/main/plugins/doris-contributor
```

Because `develop-with-evidence` and `doris-pr-description` have general coding/PR triggers, keeping this plugin separate from `plugins/doris` lets you toggle it off when working outside `apache/doris`, or mount individual skills only inside your `apache/doris` workspace via `.agents/skills.json`.
