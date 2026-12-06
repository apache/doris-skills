#!/usr/bin/env python3
# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
"""List what a Doris change adds or changes that users type, set, or read, for the Interface
changes field of its PR description.

Usage:
  interface_scan.py BASE              the change from BASE to HEAD
  interface_scan.py BASE..HEAD        the change between two commits
  interface_scan.py BASE...HEAD       the same, from the merge base of BASE and HEAD
  interface_scan.py --json RANGE      machine-readable output
  interface_scan.py --self-test       check the patterns against built-in samples

Run it from the repository. It reads the added lines of production code and build files, and
reports candidates by kind, each with its file and line:

  syntax            keywords and rules added to the SQL grammar (*.g4)
  function          names added to the FE's built-in function lists
  property          property keys: dotted keys such as iceberg.view.dialect-mode in constants
                    and annotations, and string constants in files about properties or options
  fe config         fields added to the FE Config classes
  be config         configs defined in be/src/common/config.cpp and cloud/src/common/config.h
  session variable  names added to SessionVariable.java
  output column     columns added to the result metadata of SHOW and similar commands
  error             messages of exceptions and error statuses raised in added lines
  plugin api        connector and plugin API versions in pom.xml files
  wire format       fields added under gensrc/thrift or gensrc/proto

It is a checklist, not a verdict: a candidate can be internal, and a change users see can take
a form the scan doesn't know, such as a changed default value or a changed result. Account for
each candidate in the description, as a row of Interface changes or as internal.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diff_profile  # noqa: E402

KIND_ORDER = ("syntax", "function", "property", "fe config", "be config", "session variable",
              "output column", "error", "plugin api", "wire format")
# Kinds whose names are short identifiers that a description should mention verbatim; the
# others are messages and versions, which a description paraphrases.
NAMED_KINDS = ("syntax", "function", "property", "fe config", "be config", "session variable")

DOTTED = re.compile(r'"([a-z][a-z0-9_-]*(?:\.[a-z0-9_-]+)+\.?)"')
# Strings that look dotted but are not keys: packages, file names, and versions.
NOT_A_KEY = re.compile(r"^(org|com|java|javax|io|net|jdk|sun)\.|\.(java|class|jar|xml|json|"
                       r"properties|conf|yaml|yml|txt|log|sql|so|py|sh)$|^\d")
KEY_FILE = re.compile(r"(?i)(propert|config|option)[^/]*\.java$")
KEY_CONTEXT = re.compile(r"@ConnectorProperty|\bnames\s*=\s*\{|\bstatic\s+final\s+String\s+\w+"
                         r"\s*=")
# Snake-case keys, such as table properties, count only as constants in a properties file.
SNAKE_CONSTANT = re.compile(r'static\s+final\s+String\s+\w+\s*=\s*"([a-z][a-z0-9]*_[a-z0-9_]+)"')
FUNCTION_NAME = re.compile(r'"([a-z_][a-z0-9_]*)"')
LEXER_KEYWORD = re.compile(r"^\s*([A-Z][A-Z0-9_]*)\s*:\s*'[^']+'\s*;")
# A grammar alternative or rule body that starts with two or more keywords.
PARSER_RULE = re.compile(r"^\s*(?:[a-z]\w*\s*:|\|)?\s*([A-Z][A-Z0-9_]*(?:\s+[A-Z][A-Z0-9_]*)+)")
FE_CONFIG = re.compile(r"^\s*public\s+static\s+(?:volatile\s+)?[\w<>\[\], ]+?\s+(\w+)\s*=")
BE_CONFIG = re.compile(r"^\s*(?:DEFINE|CONF)_m?[A-Za-z0-9]+\(\s*(\w+)")
SESSION_NAME = re.compile(r'^\s*public\s+static\s+final\s+String\s+\w+\s*=\s*"([^"]+)"')
OUTPUT_COLUMN = re.compile(r'addColumn\(\s*new\s+Column\(\s*"([^"]+)"')
# Where a message starts: an exception built from a string literal, or an error Status.
ERROR_JAVA = re.compile(r'new\s+\w*(?:Exception|Error)\(\s*(?:String\.format\(\s*)?(?=")')
ERROR_CPP = re.compile(r'Status::\w+(?:<[^>]*>)?\(\s*(?=")')
LITERAL = re.compile(r'"((?:[^"\\]|\\.)*)"')
PLUGIN_API = re.compile(r"<([\w.-]*api[\w.-]*version)>\s*([^<]+)<", re.I)
WIRE_FIELD = re.compile(r"^\s*(\d+)\s*:\s*(optional|required)?\s*[\w.<>, ]+?\s+(\w+)")
PROTO_FIELD = re.compile(r"^\s*(optional|required|repeated)\s+[\w.]+\s+(\w+)\s*=\s*(\d+)")


def message_at(text, start):
    """The message that starts at `start`: its string literals, with an ellipsis where an
    expression sits between them, up to the end of the statement on this line."""
    rest = text[start:].split(";")[0]
    parts, last = [], 0
    for match in LITERAL.finditer(rest):
        between = rest[last:match.start()]
        if last and re.sub(r"[\s+]", "", between):
            parts.append("...")
        parts.append(match.group(1))
        last = match.end()
    tail = re.sub(r"[\s+]", "", rest[last:])
    if parts and tail and not re.match(r"^[),]", tail):
        parts.append("...")
    # Adjacent expressions, such as db + "." + table, read as one gap.
    return re.sub(r"\.{3,}", "...", "".join(parts)).strip()


def added_lines(base, head):
    """Yield (path, line number, text) for each added line of the range."""
    out = diff_profile.git("diff", "-U0", "--no-color", "--no-ext-diff", "-M", base, head)
    path, number = None, 0
    for raw in out.split("\n"):
        if raw.startswith("+++ "):
            target = raw[4:]
            path = None if target == "/dev/null" else re.sub(r"^b/", "", target)
            continue
        if raw.startswith("@@"):
            match = re.search(r"\+(\d+)(?:,(\d+))?", raw)
            number = int(match.group(1)) if match else 0
            continue
        if path is None or raw.startswith("---"):
            continue
        if raw.startswith("+"):
            yield path, number, raw[1:]
            number += 1


def classify(path, text):
    """The candidates on one added line, as (kind, name) pairs."""
    found = []
    kind = diff_profile.kind_of(path)
    if path.endswith("pom.xml"):
        match = PLUGIN_API.search(text)
        if match:
            found.append(("plugin api", "%s %s" % (match.group(1), match.group(2).strip())))
        return found
    if kind != "code":
        return found
    if path.startswith(("gensrc/thrift/", "gensrc/proto/")):
        match = WIRE_FIELD.match(text) if path.endswith(".thrift") else PROTO_FIELD.match(text)
        if match:
            name = match.group(3) if path.endswith(".thrift") else match.group(2)
            found.append(("wire format", "%s (%s)" % (name, Path(path).name)))
        return found
    if path.endswith(".g4"):
        stripped = text.split("//")[0]
        keyword = LEXER_KEYWORD.match(stripped)
        if keyword:
            found.append(("syntax", keyword.group(1)))
        else:
            rule = PARSER_RULE.match(stripped)
            if rule:
                found.append(("syntax", re.sub(r"\s+", " ", rule.group(1))))
        return found
    if path.endswith("be/src/common/config.cpp") or path.endswith("cloud/src/common/config.h"):
        match = BE_CONFIG.match(text)
        if match:
            found.append(("be config", match.group(1)))
        return found
    if path.endswith(".java"):
        name = Path(path).name
        if name == "Config.java":
            match = FE_CONFIG.match(text)
            if match:
                found.append(("fe config", match.group(1)))
        if name == "SessionVariable.java":
            match = SESSION_NAME.match(text)
            if match:
                found.append(("session variable", match.group(1)))
        elif name.startswith("Builtin") and name.endswith("Functions.java"):
            for function in FUNCTION_NAME.findall(text):
                found.append(("function", function))
        elif KEY_FILE.search(name) or KEY_CONTEXT.search(text):
            for key in DOTTED.findall(text):
                if not NOT_A_KEY.search(key):
                    found.append(("property", key))
            if KEY_FILE.search(name):
                for key in SNAKE_CONSTANT.findall(text):
                    found.append(("property", key))
        for column in OUTPUT_COLUMN.findall(text):
            found.append(("output column", column))
        for match in ERROR_JAVA.finditer(text):
            message = message_at(text, match.end())
            if len(message) >= 6:
                found.append(("error", message))
    elif path.endswith((".cpp", ".h", ".cc", ".hpp")):
        for match in ERROR_CPP.finditer(text):
            message = message_at(text, match.end())
            if len(message) >= 6:
                found.append(("error", message))
    return found


def scan_lines(lines):
    """Candidates from (path, line, text) triples, grouped by kind, first occurrence first."""
    result = {kind: [] for kind in KIND_ORDER}
    seen = set()
    for path, number, text in lines:
        for kind, name in classify(path, text):
            if (kind, name) in seen:
                continue
            seen.add((kind, name))
            result[kind].append({"name": name, "path": path, "line": number})
    return result


def scan(spec):
    base, head = diff_profile.resolve_range(spec)
    return scan_lines(added_lines(base, head))


def names(result):
    """The candidates a description should name verbatim, for check_pr.py."""
    return [item["name"] for kind in NAMED_KINDS for item in result.get(kind, [])]


def as_text(spec, result):
    out = ["Interface candidates in %s: added lines of production code and build files." % spec,
           "A checklist, not a verdict: account for each in Interface changes or as internal.",
           ""]
    empty = True
    for kind in KIND_ORDER:
        items = result.get(kind) or []
        if not items:
            continue
        empty = False
        out.append(kind)
        for item in items:
            name = item["name"] if len(item["name"]) <= 70 else item["name"][:67] + "..."
            out.append("  %-44s %s:%d" % (name, item["path"], item["line"]))
        out.append("")
    if empty:
        out.append("No candidates found. Check the diff for changed defaults and results, which "
                   "the scan cannot see.")
    return "\n".join(out).rstrip()


SAMPLES = (
    ("fe/fe-sql-parser/src/main/antlr4/org/apache/doris/nereids/DorisLexer.g4",
     "DIALECTS: 'DIALECTS';", [("syntax", "DIALECTS")]),
    ("fe/fe-sql-parser/src/main/antlr4/org/apache/doris/nereids/DorisParser.g4",
     "    | SHOW VIEW DIALECTS FROM name=multipartIdentifier   #showViewDialects",
     [("syntax", "SHOW VIEW DIALECTS FROM")]),
    ("fe/fe-connector/fe-connector-iceberg/src/main/java/org/apache/doris/connector/iceberg/"
     "IcebergCatalogProperties.java",
     '    private static final String VIEW_DIALECT_MODE = "iceberg.view.dialect-mode";',
     [("property", "iceberg.view.dialect-mode")]),
    ("fe/fe-connector/fe-connector-iceberg/src/main/java/org/apache/doris/connector/iceberg/"
     "IcebergConnectorMetadata.java",
     '        return resolveInStatement(session, "iceberg.hms-view-relation", db, name);', []),
    ("fe/fe-core/src/main/java/org/apache/doris/datasource/Foo.java",
     '    @ConnectorProperty(names = {"paimon.table.cache.ttl", "table.cache.ttl"},',
     [("property", "paimon.table.cache.ttl"), ("property", "table.cache.ttl")]),
    ("fe/fe-common/src/main/java/org/apache/doris/common/Config.java",
     "    public static boolean enable_query_audit_always_on = false;",
     [("fe config", "enable_query_audit_always_on")]),
    ("be/src/common/config.cpp", 'DEFINE_mInt32(stream_load_response_error_rows, "5");',
     [("be config", "stream_load_response_error_rows")]),
    ("fe/fe-core/src/main/java/org/apache/doris/qe/SessionVariable.java",
     '    public static final String SHOW_HIDDEN_COLUMNS = "show_hidden_columns";',
     [("session variable", "show_hidden_columns")]),
    ("fe/fe-core/src/main/java/org/apache/doris/nereids/trees/plans/commands/ShowX.java",
     '                    .addColumn(new Column("Dialects", ScalarType.createVarchar(256)))',
     [("output column", "Dialects")]),
    ("fe/fe-core/src/main/java/org/apache/doris/nereids/rules/analysis/BindRelation.java",
     '            throw new AnalysisException("Circular external view reference: " + name);',
     [("error", "Circular external view reference: ...")]),
    ("fe/fe-core/src/main/java/org/apache/doris/nereids/rules/analysis/BindRelation.java",
     '            throw new AnalysisException("External view " + view.name() + " requires definer'
     ' rights");',
     [("error", "External view ... requires definer rights")]),
    ("fe/fe-core/src/main/java/org/apache/doris/nereids/rules/analysis/BindRelation.java",
     '            throw new AnalysisException(selection.diagnostic());', []),
    ("fe/fe-connector/fe-connector-hive/src/main/java/org/apache/doris/connector/hive/Hive.java",
     '            throw new DorisConnectorException("Hive view " + db + "." + view + " has no text");',
     [("error", "Hive view ... has no text")]),
    ("be/src/vec/exec/scan/file_scanner.cpp",
     '        return Status::InternalError("Failed to open file {}", path);',
     [("error", "Failed to open file {}")]),
    ("fe/fe-sql-parser/src/main/antlr4/org/apache/doris/nereids/DorisParser.g4",
     "showViewDialects: SHOW VIEW   DIALECTS FROM name=multipartIdentifier;",
     [("syntax", "SHOW VIEW DIALECTS FROM")]),
    ("fe/fe-sql-parser/src/main/antlr4/org/apache/doris/nereids/DorisParser.g4",
     "    | DIALECTS", []),
    ("fe/fe-core/src/main/java/org/apache/doris/catalog/BuiltinScalarFunctions.java",
     '            scalar(ArrayZip.class, "array_zip"),', [("function", "array_zip")]),
    ("fe/fe-core/src/main/java/org/apache/doris/common/util/PropertyAnalyzer.java",
     '    public static final String PROPERTIES_ROW_STORE_PAGE_SIZE = "row_store_page_size";',
     [("property", "row_store_page_size")]),
    ("fe/fe-connector/pom.xml",
     "        <connector.plugin.api.version>44.0</connector.plugin.api.version>",
     [("plugin api", "connector.plugin.api.version 44.0")]),
    ("gensrc/thrift/PlanNodes.thrift", "  12: optional i64 first_row_id",
     [("wire format", "first_row_id (PlanNodes.thrift)")]),
    ("fe/fe-core/src/test/java/org/apache/doris/FooTest.java",
     '        throw new IllegalStateException("only in a test");', []),
    ("fe/fe-core/src/main/java/org/apache/doris/Foo.java",
     '        String path = "org.apache.doris.connector";', []),
)


def self_test():
    failures = 0
    for path, text, expected in SAMPLES:
        got = classify(path, text)
        if got != expected:
            failures += 1
            print("FAIL %s: %r\n  expected %r\n  got      %r" % (Path(path).name, text.strip(),
                                                                expected, got))
    print("Self-test: %d samples, %d problems" % (len(SAMPLES), failures))
    return 0 if not failures else 1


def main(argv):
    parser = argparse.ArgumentParser(description="List the interface candidates of a change.")
    parser.add_argument("range", nargs="?", help="BASE, BASE..HEAD, or BASE...HEAD")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--self-test", action="store_true", help="check the built-in samples")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.range:
        parser.print_usage(sys.stderr)
        return 2
    try:
        result = scan(args.range)
    except diff_profile.GitError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2) if args.json else as_text(args.range, result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
