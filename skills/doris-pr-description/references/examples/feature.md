# Feature: examples

Illustrative: the PR and issue numbers, names, and results are made up. The first example adds a capability that existing users meet only when they use it; the second also changes what existing users get by default, so its Problem Summary ends with the table of differences.

````markdown
Title: [feature](iceberg) Support reading row lineage columns of Iceberg v3 tables

### Background

Iceberg v3 adds row lineage: every row carries a `_row_id` that stays the same across updates, and a `_last_updated_sequence_number` that names the commit that last changed the row. Engines expose both as hidden metadata columns, which `SELECT *` leaves out. Doris already reads v3 tables, including their deletion vectors (#58720), but not these two columns.

### What problem does this PR solve?

Issue Number: close #59001
Related PR: #58720 (Iceberg v3 deletion vectors, which this builds on)
PR Type: Feature

Problem Summary:

Users who build incremental pipelines on the row lineage columns cannot read them from Doris and fall back to Spark. This PR exposes both as hidden columns of Iceberg v3 tables. Rows that were never rewritten don't store the values; the spec has readers derive them from the data file's first row ID and data sequence number, and that derivation in the BE scan is most of the code. Queries that don't select the columns are unaffected.

For example, on a table where Spark has updated the row with `id = 7` but never touched the row with `id = 3`:

```sql
SELECT id, _row_id, _last_updated_sequence_number
FROM iceberg_catalog.db.users WHERE id IN (3, 7) ORDER BY id;
```

| Before | With this PR |
|---|---|
| `ERROR 1105 (HY000): Unknown column '_row_id' in 'table list'` | `3, 1002, 118` and `7, 1006, 125`: row 3's values are derived from its data file, row 7's are stored in the file the update wrote |

### Details

- **Change map:** +840 −30 in 22 files, of which tests are +520: a regression suite +390, 150 of them its generated `.out`, and FE unit tests +130. The production code is +320 −30, in three parts:
  1. Deriving the values that a data file doesn't store, from its first row ID plus each row's position and from its data sequence number (+180 −20 in the BE's `IcebergTableReader`). Read it first.
  2. Exposing the two hidden columns on v3 tables, which `show_hidden_columns` reveals (+80 −10 in `IcebergExternalTable`).
  3. Passing each data file's first row ID and data sequence number to the scan (+40 in `IcebergScanNode`, and +20 for two optional fields in `TIcebergFileDesc`).
- **Scope:** Read-only, for v3 tables in Iceberg catalogs (REST, HMS, and Glue). Writing row lineage is out of scope. On v1 and v2 tables the columns don't exist, and selecting them fails with `Unknown column`.
- **Design:** Hidden columns, as defined by the Iceberg v3 spec and as Spark and Trino expose them, so that queries move between engines unchanged. A table function such as `iceberg_row_lineage(tbl)` was considered and rejected, because predicates on its output cannot be pushed down into the scan. Proposed in #59001, opened with this PR; not discussed yet.
- **Usage:** Filter on the columns like any other column:

  ```sql
  SELECT _row_id, _last_updated_sequence_number, id, name
  FROM iceberg_catalog.db.users
  WHERE _last_updated_sequence_number > 120;
  ```

- **Interface changes:**

  | Kind | Name | Values and default | Notes |
  |---|---|---|---|
  | Output | Hidden column `_row_id` | `BIGINT`, on v3 tables | Left out of `SELECT *` and `DESC` unless `show_hidden_columns` is `true` |
  | Output | Hidden column `_last_updated_sequence_number` | `BIGINT`, on v3 tables | The same |
  | Session variable | `show_hidden_columns` (existing) | `false` | Now also reveals these two columns |

- **Default behavior:** Always available on v3 tables, and hidden by default.
- **Compatibility:** Queries that select the new columns need upgraded BEs; during a rolling upgrade, an old BE rejects them with an error instead of returning wrong values. Other queries are unaffected. Nothing changes in metadata or the image, so downgrading is safe.
- **Follow-up plan:** Write support is tracked in #59002.

### Testing

- New regression suite `external_table_p0/iceberg/test_iceberg_v3_row_lineage.groovy`: reads both columns from v3 tables written by Spark, including after updates and after deletes with deletion vectors; filters and joins on `_row_id`; and checks the error when selecting the columns from a v2 table. Run locally with REST and HMS catalogs against the Iceberg docker environment.
- New FE unit test for resolving hidden columns with `show_hidden_columns` on and off.

### Release note

Support reading the row lineage columns `_row_id` and `_last_updated_sequence_number` of Iceberg v3 tables.

### Check List (For Author)

- Behavior changed: No
- Does this need documentation: Yes (apache/doris-website#2401)
- Pre-submission status: Partially verified: not run against a Glue catalog, which needs AWS credentials

### AI Disclosure

- Tool: Claude Code (Claude Opus 5.5)
- Generated: the FE planning code, the regression suite, and this description
- Human review: The author reviewed the FE changes line by line and checked the regression suite for coverage.
- Process:
  - Investigated: the row lineage sections of the Iceberg v3 spec; how Spark and Trino expose the two columns; and a v3 table that Spark 4.0 had updated and deleted from, to see which rows store the values and which don't.
  - Weighed: hidden columns against a table function (see Design), taken by the agent and reviewed by the author; reusing `show_hidden_columns` instead of a new session variable, the author's correction.
  - Checked: the self-review covered v1 and v2 tables, deletion vectors, old BEs during a rolling upgrade, and the code-review checklist.
  - Not examined: the scan cost of the derivation on tables with many small files.
- Prompts:
  1. Expose `_row_id` and `_last_updated_sequence_number` of Iceberg v3 tables as hidden columns.
  2. Drop the new session variable from the first version and reuse `show_hidden_columns`.
  3. Add negative cases for v2 tables.
````

````markdown
Title: [feature](iceberg) Create Iceberg tables in format version 3 by default

### Background

An Iceberg table's format version says which kinds of metadata and delete files the table may contain. Version 3 adds deletion vectors, which mark deleted rows with one bitmap per data file instead of separate delete files; an engine must support version 3 to read such a table at all. Doris reads v3 tables (#58720), but `CREATE TABLE` in an Iceberg catalog always creates a v2 table unless the table's properties set `"format-version"`, and Doris can't delete from v3 tables.

### What problem does this PR solve?

Issue Number: close #59310
Related PR: #58720 (reading Iceberg v3 tables, which this builds on)
PR Type: Feature

Problem Summary:

Users who load Iceberg tables from Doris and delete from them write a position delete file for every `DELETE`, which slows their reads until the table is compacted. This PR lets Doris write deletion vectors on v3 tables, and makes version 3 the default for the tables Doris creates, through a new catalog property. Tables that exist before the upgrade keep their version, and an engine without v3 support can't read the new tables, so the property can bring back version 2.

```sql
CREATE TABLE iceberg_catalog.db.events (id BIGINT, ts DATETIME);
DELETE FROM iceberg_catalog.db.events WHERE id = 1;
```

| | Before | After |
|---|---|---|
| `"format-version"` in `SHOW CREATE TABLE` | `"2"` | `"3"` |
| What the `DELETE` writes | a position delete file | a deletion vector |

| Case | Before | After | To keep the old behavior |
|---|---|---|---|
| `CREATE TABLE` in an Iceberg catalog, without `"format-version"` | creates a v2 table | creates a v3 table, which engines without v3 support can't read | Set the catalog property `iceberg.table.default-format-version` to `2` |
| `DELETE` and `UPDATE` on those tables | write position delete files | write deletion vectors | The same |

### Details

- **Change map:** +610 −40 in 18 files, of which tests are +380: a regression suite +300, 120 of them its generated `.out`, and FE unit tests +80. The production code is +230 −40, in two parts:
  1. Writing deletion vectors for `DELETE` and `UPDATE` on v3 tables (+170 −30 in the BE's `IcebergDeleteSink` and the new `IcebergDeletionVectorWriter`). Read it first.
  2. The default format version: the catalog property and where `CREATE TABLE` applies it (+60 −10 in `IcebergCatalogProperties` and `IcebergMetadataOps`).
- **Scope:** Creating v3 tables, and deletion vectors for `DELETE` and `UPDATE`, in every Iceberg catalog type. Upgrading an existing table to version 3 is out of scope: `ALTER TABLE ... SET PROPERTIES ("format-version" = "3")` keeps failing with `Cannot upgrade format version`.
- **Design:** A catalog property, so that each catalog follows the engines that share it: a catalog shared with an engine that lacks v3 support stays on version 2, and a catalog only Doris writes moves to 3. A session variable was rejected, because a table's version should not depend on who created it. Proposed in #59310, opened with this PR; not discussed yet.
- **Usage:** Keep creating v2 tables in one catalog:

  ```sql
  ALTER CATALOG iceberg_catalog SET PROPERTIES ("iceberg.table.default-format-version" = "2");
  ```

  A table's own `"format-version"` overrides the catalog property.
- **Interface changes:**

  | Kind | Name | Values and default | Notes |
  |---|---|---|---|
  | Catalog property | `iceberg.table.default-format-version` | `1`, `2`, or `3`; default `3` | Read when a table is created, so `ALTER CATALOG` affects only later tables |
  | Table property | `"format-version"` (existing) | Now also accepts `3` | Overrides the catalog property |
  | Error | `Unsupported Iceberg format version: 4` | | For any other value of either property |

- **Default behavior:** New tables are v3 unless the catalog property or the table's `"format-version"` says otherwise.
- **Compatibility:** During a rolling upgrade, an old FE still creates v2 tables; both versions are valid tables. An old BE can't write deletion vectors, so a `DELETE` on a v3 table that reaches one fails with `Unsupported delete file format` instead of writing a wrong file. Nothing changes in the Doris metadata or the image. After a downgrade, Doris still reads the v3 tables created here, but can't delete from them.

### Testing

- New regression suite `external_table_p0/iceberg/write/test_iceberg_v3_default.groovy`: creates tables with the default, with the catalog property at `2`, and with `"format-version"` set on the table; runs `DELETE` and `UPDATE` on each; and reads every table back from Spark 4.0 in the Iceberg docker environment. Run locally with REST and HMS catalogs.
- New FE unit tests for resolving the format version from the two properties, including the error for unsupported values.

### Release note

Tables that Doris creates in Iceberg catalogs now use format version 3, and `DELETE` and `UPDATE` on them write deletion vectors. Engines without v3 support can't read these tables; set the catalog property `iceberg.table.default-format-version` to `2` to keep creating v2 tables.

### Check List (For Author)

- Behavior changed: Yes (see Problem Summary)
- Does this need documentation: Yes (apache/doris-website#2433)
- Pre-submission status: Partially verified: not run against a Glue catalog, which needs AWS credentials

### AI Disclosure

- Tool: Claude Code (Claude Opus 5.5)
- Generated: the FE changes, the regression suite, and this description
- Human review: The author reviewed all of the code and ran the regression suite locally.
- Process:
  - Investigated: the deletion vector format in the Iceberg v3 spec; which engines and versions read v3 tables; and where Doris sets a new table's format version today.
  - Weighed: a catalog property against a session variable (see Design), taken by the agent and reviewed by the author; making version 3 the default rather than opt-in, taken by the author.
  - Checked: the self-review covered `UPDATE`, old BEs during a rolling upgrade, downgrade, and the code-review checklist.
  - Not examined: the read cost of deletion vectors against position delete files for tables with frequent small deletes.
````
