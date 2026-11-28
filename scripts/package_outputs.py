#!/usr/bin/env python3
"""Assemble the Playground submission outputs directory for this skill.

Why this exists
---------------
`playground submit --outputs DIR` copies DIR verbatim to `outputs/` *and*
`results/` inside the ARM bundle.  The platform precheck requires a top-level
`SKILL.md` in the submitted outputs directory (so both copies carry it) and
rejects any non-text file as an unsupported Skill resource.

This script merges the generated results with the skill manifest:

    package_outputs.py --results results --skill submission/SKILL.md --out pack

It refuses to build a directory that would fail the documented limits
(<=50 UTF-8 text files, <=500KB each, <=2MB total).
"""

import argparse
import os
import shutil
import sys

TEXT_EXT = {
    ".md", ".markdown", ".json", ".jsonl", ".txt", ".py", ".yml", ".yaml",
    ".toml", ".cfg", ".ini", ".csv", ".tex", ".bib",
}
MAX_FILES = 50
MAX_FILE_BYTES = 500 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024
SKIP_NAMES = {"__pycache__", ".DS_Store", "Thumbs.db"}


def fail(message):
    print("ERROR: " + message, file=sys.stderr)
    raise SystemExit(1)


def walk_files(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_NAMES)
        for name in sorted(files):
            if name in SKIP_NAMES:
                continue
            path = os.path.join(base, name)
            yield path, os.path.relpath(path, root).replace(os.sep, "/")


def validate_skill(path):
    if not os.path.isfile(path):
        fail("SKILL.md not found: %s" % path)
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        fail("SKILL.md must start with YAML frontmatter ('---')")
    end = None
    for index in range(1, min(len(lines), 60)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        fail("SKILL.md frontmatter is not closed with '---'")
    head = "\n".join(lines[1:end])
    for key in ("name:", "description:"):
        if key not in head:
            fail("SKILL.md frontmatter is missing %r" % key)
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", required=True, help="directory with result.json/notes.md/verification.json")
    parser.add_argument("--skill", required=True, help="path to the skill's SKILL.md")
    parser.add_argument("--out", required=True, help="outputs directory to build (recreated)")
    args = parser.parse_args()

    results = os.path.abspath(args.results)
    skill = os.path.abspath(args.skill)
    out = os.path.abspath(args.out)
    if not os.path.isdir(results):
        fail("results directory not found: %s" % results)
    if os.path.abspath(out) in (results, os.path.dirname(skill) or results):
        fail("--out must be a separate directory")
    skill_text = validate_skill(skill)

    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)

    for path, rel in walk_files(results):
        target = os.path.join(out, rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(path, target)

    manifest = os.path.join(out, "SKILL.md")
    with open(manifest, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(skill_text)

    files = list(walk_files(out))
    total = 0
    for path, rel in files:
        ext = os.path.splitext(rel)[1].lower()
        if ext not in TEXT_EXT:
            fail("non-text file would be rejected by the precheck: %s" % rel)
        size = os.path.getsize(path)
        if size > MAX_FILE_BYTES:
            fail("file over 500KB: %s (%d bytes)" % (rel, size))
        total += size
    if len(files) > MAX_FILES:
        fail("more than %d files: %d" % (MAX_FILES, len(files)))
    if total > MAX_TOTAL_BYTES:
        fail("total bytes over 2MB: %d" % total)

    print("packaged %d files, %d bytes -> %s" % (len(files), total, out))
    print("top-level SKILL.md: yes (frontmatter ok)")
    for _, rel in files:
        print("  " + rel)


if __name__ == "__main__":
    main()
