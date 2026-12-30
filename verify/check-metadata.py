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
"""Offline checks for symlinks, Antigravity plugin manifests, SKILL.md frontmatter, and doc links."""

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
GHA = os.environ.get("GITHUB_ACTIONS", "").lower() == "true"
LOGO_EXTS = {".png", ".svg", ".jpg", ".jpeg", ".webp"}
MAX_SKILL_BODY_BYTES = 24000
DOC_FILES = ("README.md", "CLI-CONTRACT.md")

try:
    import yaml  # type: ignore
except ImportError:
    yaml = None

RUBY = shutil.which("ruby")

errors: list[str] = []
warnings: list[str] = []


def rel(path: pathlib.Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix() if path.is_absolute() else path.as_posix()


def report_error(path: pathlib.Path | str, msg: str) -> None:
    p = rel(path) if isinstance(path, pathlib.Path) else path
    errors.append(f"{p}: {msg}")
    if GHA:
        print(f"::error file={p}::{msg}")
    else:
        print(f"ERROR: {p}: {msg}")


def report_warning(path: pathlib.Path | str, msg: str) -> None:
    p = rel(path) if isinstance(path, pathlib.Path) else path
    warnings.append(f"{p}: {msg}")
    if GHA:
        print(f"::warning file={p}::{msg}")
    else:
        print(f"WARN: {p}: {msg}")


def is_within(child: pathlib.Path, parent: pathlib.Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def check_symlinks() -> None:
    for dirpath, dirnames, filenames in os.walk(ROOT, followlinks=False):
        if ".git" in dirnames:
            dirnames.remove(".git")
        base = pathlib.Path(dirpath)
        for name in dirnames + filenames:
            p = base / name
            if p.is_symlink():
                report_error(p.relative_to(ROOT), f"symlink is not allowed (points to {os.readlink(p)})")


def check_manifests() -> int:
    manifests = sorted(ROOT.glob("skills/*/.antigravity-plugin/plugin.json"))
    if not manifests:
        report_error("skills", "no Antigravity plugin manifests found at skills/*/.antigravity-plugin/plugin.json")
        return 0

    seen_names: dict[str, str] = {}
    for manifest in manifests:
        mrel = manifest.relative_to(ROOT).as_posix()
        plugin_root = manifest.parent.parent
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            report_error(mrel, f"invalid JSON: {exc}")
            continue

        if not isinstance(data, dict):
            report_error(mrel, "manifest root must be a JSON object")
            continue

        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            report_error(mrel, "missing or empty string field 'name'")
        elif name in seen_names:
            report_error(mrel, f"duplicate plugin name '{name}' (already defined in {seen_names[name]})")
        else:
            seen_names[name] = mrel

        desc = data.get("description")
        if not isinstance(desc, str) or not desc.strip():
            report_error(mrel, "missing or empty string field 'description'")

        if "skills" in data:
            skills_val = data["skills"]
            if not isinstance(skills_val, list) or not skills_val or not all(
                isinstance(s, str) and s.strip() for s in skills_val
            ):
                report_error(mrel, "'skills' must be a non-empty array of relative path strings")
            else:
                for entry in skills_val:
                    ep = pathlib.PurePosixPath(entry)
                    if ep.is_absolute() or os.path.isabs(entry):
                        report_error(mrel, f"skills entry '{entry}' must be relative")
                        continue
                    target = (plugin_root / entry).resolve()
                    if not is_within(target, plugin_root):
                        report_error(mrel, f"skills entry '{entry}' escapes plugin root")
                        continue
                    if not target.is_dir():
                        report_error(mrel, f"skills entry '{entry}' does not resolve to an existing directory")
                        continue
                    has_skill = any((child / "SKILL.md").is_file() for child in target.iterdir() if child.is_dir())
                    if not has_skill:
                        report_error(mrel, f"skills entry '{entry}' contains no immediate skill directory with SKILL.md")

        if "logo" in data:
            logo = data["logo"]
            if not isinstance(logo, str) or not logo.strip():
                report_error(mrel, "'logo' must be a non-empty relative path string")
            else:
                lp = pathlib.PurePosixPath(logo)
                if lp.is_absolute() or os.path.isabs(logo):
                    report_error(mrel, f"logo path '{logo}' must be relative")
                elif any(part.startswith(".") or part == "__pycache__" for part in lp.parts):
                    report_error(mrel, f"logo path '{logo}' contains a dot-prefixed or __pycache__ component")
                elif lp.suffix.lower() not in LOGO_EXTS:
                    report_error(mrel, f"logo path '{logo}' must end with one of {sorted(LOGO_EXTS)}")
                else:
                    target = (plugin_root / logo).resolve()
                    if not is_within(target, plugin_root):
                        report_error(mrel, f"logo path '{logo}' escapes plugin root")
                    elif not target.is_file():
                        report_error(mrel, f"logo file '{logo}' does not exist")

    return len(manifests)


def parse_yaml_error(frontmatter: str) -> str | None:
    if yaml is not None:
        try:
            yaml.safe_load(frontmatter)
            return None
        except Exception as exc:
            return str(exc).splitlines()[0].strip()
    if RUBY is not None:
        proc = subprocess.run(
            [RUBY, "-E", "UTF-8", "-ryaml", "-e", "YAML.safe_load(STDIN.read)"],
            input=frontmatter,
            text=True,
            encoding="utf-8",
            capture_output=True,
        )
        if proc.returncode != 0:
            lines = [
                ln.strip()
                for ln in proc.stderr.splitlines()
                if ln.strip() and not ln.strip().startswith("Ignoring ")
            ]
            return lines[0] if lines else "YAML parse error"
        return None
    return None


def check_skills() -> int:
    skill_files = sorted((ROOT / "skills").rglob("SKILL.md"))
    if not skill_files:
        report_error("skills", "no SKILL.md files found under skills/")
        return 0

    if yaml is None and RUBY is None:
        report_warning("skills", "neither PyYAML nor ruby is installed; skipping strict YAML frontmatter check")

    for sf in skill_files:
        srel = sf.relative_to(ROOT).as_posix()
        text = sf.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        if not m:
            report_error(srel, "missing YAML frontmatter delimited by '---'")
            continue

        fm = m.group(1)
        for field in ("name", "description"):
            fm_match = re.search(rf"^{field}:[ \t]*(.*)$", fm, re.M)
            if not fm_match or not fm_match.group(1).strip():
                report_error(srel, f"frontmatter missing non-empty '{field}:' field")

        yaml_err = parse_yaml_error(fm)
        if yaml_err is not None:
            report_warning(srel, f"YAML frontmatter parse error (warn-only): {yaml_err}")

        # Top-level skills live at skills/<group>/<skill>/SKILL.md (4 path parts).
        parts = sf.relative_to(ROOT).parts
        if len(parts) == 4:
            body_bytes = len(text[m.end():].encode("utf-8"))
            if body_bytes > MAX_SKILL_BODY_BYTES:
                report_warning(
                    srel,
                    f"body is {body_bytes} bytes; Antigravity loads only the first {MAX_SKILL_BODY_BYTES} bytes",
                )

    return len(skill_files)


def check_doc_links() -> int:
    checked = 0
    for doc in DOC_FILES:
        doc_path = ROOT / doc
        if not doc_path.is_file():
            report_error(doc, "expected documentation file is missing")
            continue
        text = doc_path.read_text(encoding="utf-8")

        for m in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
            target = m.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path_part = target.split("#", 1)[0]
            if not path_part:
                continue
            checked += 1
            if not (ROOT / path_part).exists():
                report_error(doc, f"broken relative link '{target}'")

        for m in re.finditer(r"`(skills/[^`\s]+)`", text):
            target = m.group(1)
            if any(ch in target for ch in "*<>"):
                continue
            checked += 1
            if not (ROOT / target).exists():
                report_error(doc, f"broken backticked path '{target}'")

    return checked


def main() -> int:
    check_symlinks()
    manifest_count = check_manifests()
    skill_count = check_skills()
    link_count = check_doc_links()

    print(
        f"Checked {manifest_count} plugin manifest(s), {skill_count} SKILL.md file(s), "
        f"{link_count} doc link(s)/path(s): {len(warnings)} warning(s), {len(errors)} error(s)."
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
