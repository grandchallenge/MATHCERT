#!/usr/bin/env python3
"""Bind the admitted source gate to the actual GitHub transition.

Validator: MATH-PROGRAMME@3335980b0f7bfdb4ae73e04b8318b030e0eba244
ci/math_markdown_gate.py, Git blob d76a71ac10e28d72a5985d0ccdfedf41081a5acd.
No renderer claim; this is a changed-source gate.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from math_markdown_gate import newly_introduced

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"[0-9a-f]{40}")


def git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo)


def revision(value):
    if not SHA.fullmatch(value or "") or value == "0" * 40:
        raise ValueError("missing or invalid transition SHA")
    return value


def endpoints(repo, kind, event, expected):
    head = revision(expected)
    if git(repo, "rev-parse", "HEAD").decode().strip() != head:
        raise ValueError("wrong transition checkout")
    if kind == "workflow_dispatch":
        return None
    if kind == "pull_request":
        pr = event["pull_request"]
        subject = revision(pr["head"]["sha"])
        parents = git(repo, "rev-list", "--parents", "-n", "1", head).decode().split()
        if len(parents) != 3 or parents[2] != subject:
            raise ValueError("wrong PR synthetic merge parent")
        base = revision(parents[1])
    elif kind == "push":
        base = revision(event["before"])
        if revision(event["after"]) != head:
            raise ValueError("wrong push endpoint")
    else:
        raise ValueError("unsupported transition event: " + kind)
    return base, head


def transition_issues(repo, base, head):
    # NUL-separated paths and no rename detection: renamed-to paths are new
    # documents, and missing candidate content is never silently accepted.
    raw = git(repo, "diff", "--no-renames", "--name-status", "-z",
              "--diff-filter=AMT", base, head, "--")
    fields = raw.split(b"\0")
    if fields[-1] != b"" or (len(fields)-1) % 2:
        raise ValueError("invalid change inventory")
    errors = []
    for status, path_bytes in zip(fields[:-1:2], fields[1:-1:2]):
        path = path_bytes.decode("utf-8")
        if not path.lower().endswith(".md"):
            continue
        if status not in (b"A", b"M", b"T"):
            raise ValueError("unsupported Markdown change status")
        if status == b"T":
            raise ValueError("Markdown file type changed: " + path)
        # Do not follow symbolic links or interpret symlink destinations as prose.
        mode = git(repo, "--literal-pathspecs", "ls-tree", "-z", head, "--", path).split(b" ", 1)[0]
        if mode not in (b"100644", b"100755"):
            raise ValueError("non-regular Markdown source: " + path)
        current = git(repo, "show", head + ":" + path).decode("utf-8")
        former = "" if status == b"A" else git(repo, "show", base + ":" + path).decode("utf-8")
        for kind, context, line in newly_introduced(former, current):
            errors.append(f"{path}:{line}: {kind}: {context[:125]}")
    return errors


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    pair = endpoints(ROOT, os.environ["GITHUB_EVENT_NAME"], event, os.environ["GITHUB_SHA"])
    if pair is None:
        print("MATH_MARKDOWN_TRANSITION_NOT_APPLICABLE: manual execution, no base")
        return 0
    base, head = pair
    problems = transition_issues(ROOT, base, head)
    for problem in problems:
        print(problem, file=sys.stderr)
    print(f"MATH_MARKDOWN_TRANSITION base={base} head={head} new_defects={len(problems)}")
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
