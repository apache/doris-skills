# Apache Doris Plugin (Cluster Skills)

Antigravity plugin packaging the cluster-side skills from [`apache/doris-skills`](https://github.com/apache/doris-skills).

## Bundled Skills

- `doris-architecture-advisor`: Workload-aware architecture design, model choice, ingestion strategy, and sizing-first planning.
- `doris-best-practices`: Table design (`CREATE TABLE`), partitioning/bucketing, cluster sizing, and runtime query investigation.
- `doris-debug`: Production diagnostic suite (symptom router + 10 domain skills).
- `doris-profile-reader`: Query runtime profile interpretation and bottleneck triage.

## Install

```bash
agy plugin install https://github.com/apache/doris-skills/tree/main/plugins/doris
```

## Optional: `doriscli`

These skills pair with [`doriscli`](https://github.com/apache/doris-cli) (`npm install -g @apache-doris/doriscli`) and fall back to MySQL-protocol SQL plus the Doris FE HTTP API when `doriscli` is not installed.
