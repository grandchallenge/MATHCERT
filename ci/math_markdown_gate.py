#!/usr/bin/env python3
"""PR source-first mathematical Markdown gate.

Inspect every newly added or modified Markdown file against its protected-base
version; reject *new* source defects and grandfather unchanged historical ones.
Use this before accepting a new mathematical source, not as a post-publication fix.

The gate checks GFM/MkDocs-compatible source structure. It is not a substitute
for rendered HTML checks or a real browser's MathJax/KaTeX paint pass.
"""
from __future__ import annotations

import argparse
from collections import Counter
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FENCE = re.compile(r"^\s{0,3}(\x60{3,}|~{3,})")
CODE = re.compile(r"(\x60+).*?\1")
DOLLAR = re.compile(r"(?<!\\)(?<!\$)\$(?!\$)")
DOUBLE = re.compile(r"(?<!\\)\$\$")
LEGACY = ((r"\\\(", "legacy-inline-delimiter"),
          (r"\\\[", "legacy-display-delimiter"))
ADJACENT = re.compile(r"[\w-]")


# Structural checks on each complete TeX body. Delimiter balance alone cannot
# detect these failures. This is deliberately not a macro allowlist or a TeX
# engine; renderer-specific command support remains a separate check.
TEX_TOKEN = re.compile(r"\\(?:[A-Za-z]+|[^\n])|[{}%]")
TEX_ENV_NAME = re.compile(r"\s*\{([A-Za-z][A-Za-z0-9*@_-]*)\}")
TEX_REQUIRED_ARGS = {"frac": 2, "dfrac": 2, "tfrac": 2, "binom": 2,
                     "dbinom": 2, "tbinom": 2}


def tex_body_issues(body: str) -> list[str]:
    """Conservative structural errors; allow escaped braces and verbatim text.

    Common fraction/binomial macros take two TeX tokens/groups (braces are
    optional for a single token). Do not guess custom macro arity.
    """
    problems: set[str] = set()
    groups: list[int] = []
    environments: list[tuple[str, int]] = []
    delimiters: list[int] = []
    pos = 0

    def skip_space(i: int) -> int:
        while i < len(body):
            if body[i].isspace():
                i += 1
            elif body[i] == "%":
                end = body.find("\n", i)
                i = len(body) if end < 0 else end + 1
            else:
                break
        return i

    def verbatim_end(i: int) -> int | None:
        if i < len(body) and body[i] == "*":
            i += 1
        if i >= len(body) or body[i].isspace():
            return None
        end = body.find(body[i], i + 1)
        newline = body.find("\n", i + 1)
        return end + 1 if end >= 0 and (newline < 0 or end < newline) else None

    # Arity inference is not sound in the presence of user definitions,
    # token aliases or expansion controls. Leave those to the real renderer.
    infer_arity = not re.search(
        r"\\(?:def|gdef|edef|xdef|let|newcommand|renewcommand|providecommand|csname|expandafter)\b",
        body,
    )

    def argument_end(i: int) -> int | None:
        i = skip_space(i)
        if i >= len(body) or body[i] == "}":
            return None
        if body[i] == "{":
            depth = 1
            i += 1
            while i < len(body):
                if body[i] == "\\":
                    token = TEX_TOKEN.match(body, i)
                    if token is None:
                        return None
                    i = token.end()
                    if token.group() == r"\verb":
                        end = verbatim_end(i)
                        if end is None:
                            return None
                        i = end
                    continue
                if body[i] == "%":
                    end = body.find("\n", i)
                    i = len(body) if end < 0 else end + 1
                    continue
                if body[i] == "{":
                    depth += 1
                elif body[i] == "}":
                    depth -= 1
                    if depth == 0:
                        return i + 1
                i += 1
            return None
        if body[i] == "\\":
            token = TEX_TOKEN.match(body, i)
            if token is None or token.group() in (r"\end", r"\right", r"\\"):
                return None
            return token.end()
        return i + 1

    while match := TEX_TOKEN.search(body, pos):
        token = match.group()
        pos = match.end()
        if token == "%":
            end = body.find("\n", pos)
            pos = len(body) if end < 0 else end + 1
        elif token == "{":
            groups.append(match.start())
        elif token == "}":
            if groups:
                groups.pop()
            else:
                problems.add("tex-unmatched-closing-brace")
        elif token == r"\verb":
            end = verbatim_end(pos)
            if end is None:
                problems.add("tex-unclosed-verbatim")
                newline = body.find("\n", pos)
                pos = len(body) if newline < 0 else newline + 1
            else:
                pos = end
        elif token in (r"\begin", r"\end"):
            name = TEX_ENV_NAME.match(body, pos)
            if name is None:
                problems.add("tex-malformed-environment-name")
                continue
            pos = name.end()
            if token == r"\begin":
                environments.append((name.group(1), len(groups)))
            elif not environments or environments[-1] != (name.group(1), len(groups)):
                problems.add("tex-mismatched-environment")
            else:
                environments.pop()
        elif token == r"\left":
            delimiters.append(len(groups))
        elif token == r"\right":
            if not delimiters or delimiters[-1] != len(groups):
                problems.add("tex-unmatched-right")
            else:
                delimiters.pop()
        elif infer_arity and token[1:] in TEX_REQUIRED_ARGS:
            cursor = pos
            for _ in range(TEX_REQUIRED_ARGS[token[1:]]):
                end = argument_end(cursor)
                if end is None:
                    problems.add("tex-missing-macro-argument")
                    break
                cursor = end

    if groups:
        problems.add("tex-unclosed-brace")
    if environments:
        problems.add("tex-unclosed-environment")
    if delimiters:
        problems.add("tex-unclosed-left")
    return sorted(problems)


def issues(source: str) -> list[tuple[str, str, int]]:
    """Return (kind, stable context fingerprint, 1-based line) for source defects."""
    # splitlines() silently treats form feed and vertical tab as line breaks;
    # preserve them so that escaped-string corruption is visible to the gate.
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[tuple[str, str, int]] = []

    def add(kind: str, context: str, line: int) -> None:
        out.append((kind, context.strip()[:220], line))

    fence = None
    script = False
    in_display = False
    opened = 0
    display_has_body = False
    display_body: list[str] = []

    def check_body(body: str, line: int) -> None:
        # Use the complete expression identity, not a truncated source line,
        # so a new error after column 220 cannot hide behind historical debt.
        for kind in tex_body_issues(body):
            out.append((kind, body.strip(), line))

    for index, raw in enumerate(lines):
        n = index + 1
        marker = FENCE.match(raw)
        if marker:
            text = marker.group(1)
            if fence is None:
                fence = (text[0], len(text))
            elif fence[0] == text[0] and len(text) >= fence[1]:
                fence = None
            continue
        if fence is not None:
            continue
        if re.search(r"<(?:script|style)\b", raw, re.I):
            script = True
        if script:
            if re.search(r"</(?:script|style)>", raw, re.I):
                script = False
            continue

        line = CODE.sub("", raw)
        for char in sorted(set(line)):
            if ord(char) < 32 and char != "\t":
                add("unexpected-control-character",
                    f"U+{ord(char):04X}: {line!r}", n)
        stripped = line.strip()
        if stripped == "$$":
            if not in_display:
                opened = n
                display_has_body = False
                display_body = []
                if index > 0 and lines[index-1].strip():
                    add("display-opening-needs-blank-line", lines[index-1], n)
                in_display = True
            else:
                if not display_has_body:
                    add("empty-display", lines[opened-1] if opened else "$$", n)
                if index+1 < len(lines) and lines[index+1].strip():
                    add("display-closing-needs-blank-line", lines[index+1], n)
                check_body("\n".join(display_body), opened)
                in_display = False
            continue

        if re.search(r"\\operatorname\b", line):
            add("unsupported-operatorname", line, n)
        for pattern, kind in LEGACY:
            if re.search(pattern, line):
                add(kind, line, n)

        if in_display:
            display_has_body |= bool(stripped)
            display_body.append(line)
            if DOUBLE.search(line):
                add("inline-double-dollar-within-display", line, n)
            continue

        if DOUBLE.search(line):
            add("display-delimiter-not-on-own-line", line, n)

        dollar_positions = [match.start() for match in DOLLAR.finditer(line)]
        if len(dollar_positions) % 2:
            add("unpaired-inline-dollar", line, n)
        for start, end in zip(dollar_positions[::2], dollar_positions[1::2]):
            check_body(line[start+1:end], n)
            if start+1 == end:
                add("empty-inline-math", line, n)
            left = line[start-1] if start else ""
            right = line[end+1] if end+1 < len(line) else ""
            if ADJACENT.search(left) or ADJACENT.search(right):
                add("inline-math-touching-prose", line, n)
    if in_display:
        add("unclosed-display", lines[opened-2] if opened >= 2 else "$$", opened)
    return out


def newly_introduced(base: str, current: str) -> list[tuple[str, str, int]]:
    """Compare stable (kind, context) fingerprints, not drifting line numbers."""
    old = Counter((kind, ctx) for kind, ctx, _ in issues(base))
    new = issues(current)
    additions: list[tuple[str, str, int]] = []
    for finding in new:
        key = finding[:2]
        if old[key]:
            old[key] -= 1
        else:
            additions.append(finding)
    return additions


def git_text(repo: Path, rev: str, path: str) -> str | None:
    run = subprocess.run(["git", "show", f"{rev}:{path}"], cwd=repo,
                         text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if run.returncode != 0:
        return None
    return run.stdout


def git_changed(repo: Path, base: str, head: str) -> list[str]:
    run = subprocess.run(["git", "diff", "--name-only", "--diff-filter=ACMR",
                          base, head, "--"], cwd=repo, text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if run.returncode:
        raise RuntimeError(f"cannot inspect material diff: {run.stderr.strip()}")
    return sorted(p for p in run.stdout.splitlines() if p.endswith(".md"))


def check_transition(repo: Path, base: str, head: str,
                     paths: list[str] | None = None) -> list[str]:
    errors: list[str] = []
    if paths is None:
        paths = git_changed(repo, base, head)
    for path in paths:
        # All mathematical Markdown, including research outside docs/.
        if not path.endswith(".md"):
            continue
        if Path(path).is_absolute() or ".." in Path(path).parts:
            raise ValueError(f"unsafe candidate path: {path}")
        now = git_text(repo, head, path)
        if now is None:  # deleted or renamed-away path
            continue
        former = git_text(repo, base, path) or ""
        for kind, context, line in newly_introduced(former, now):
            errors.append(f"{path}:{line}: {kind}: {context[:125]}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--file", action="append", default=[])
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    problems: list[str] = []
    if args.file:
        for path in args.file:
            contents = Path(path).read_text(encoding="utf-8")
            for kind, context, line in issues(contents):
                problems.append(f"{path}:{line}: {kind}: {context[:125]}")
    else:
        if not args.base or not args.head:
            parser.error("use --file or both --base and --head")
        problems = check_transition(args.root, args.base, args.head)
    if problems:
        for error in problems:
            print(error, file=sys.stderr)
        print(f"mathematical Markdown source gate: FAIL ({len(problems)} new defects)",
              file=sys.stderr)
        return 1
    print("mathematical Markdown source gate: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
