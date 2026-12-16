#!/usr/bin/env python3
"""Snapshot repos, open them in one VS Code window, and list or strip review markers.

A marker is a one-line comment whose first token is a tag and a colon, e.g. `// R: rename this`.
Only uncommitted lines are scanned, so committed text that looks like a marker is left alone.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

HUMAN = {"r": "R", "review": "R", "q": "Q", "question": "Q", "n": "N", "nitpick": "N"}
INTENT = {"i": "I", "intent": "I"}
TAGS = {**HUMAN, **INTENT}
KINDS = {"human": set(HUMAN), "intent": set(INTENT), "all": set(TAGS)}

TAG = "(?P<tag>" + "|".join(sorted(TAGS, key=len, reverse=True)) + ")"


def line_style(opener: str) -> re.Pattern[str]:
    # The opener must start the line or follow whitespace, so `http://r:8080` is not a marker.
    return re.compile(rf"(?:^|(?<=\s)){re.escape(opener)}[ \t]*{TAG}:(?P<text>.*)$", re.I)


def block_style(opener: str, closer: str) -> re.Pattern[str]:
    return re.compile(rf"{re.escape(opener)}[ \t]*{TAG}:(?P<text>.*?){re.escape(closer)}", re.I)


SLASH = line_style("//")
HASH = line_style("#")
DASH = line_style("--")
HTML = block_style("<!--", "-->")
C_BLOCK = block_style("/*", "*/")
ALL_STYLES = (SLASH, HASH, DASH, HTML, C_BLOCK)

STYLES_BY_EXT = {
    **dict.fromkeys(
        "java kt kts groovy gradle js mjs cjs jsx ts tsx c h cc cpp hpp cs go rs swift scala dart php proto "
        "jsonc json5 scss less".split(),
        (SLASH, C_BLOCK),
    ),
    **dict.fromkeys(
        "py sh bash zsh fish yaml yml toml rb pl properties conf cfg ini tf nix r ps1".split(), (HASH,)
    ),
    **dict.fromkeys("sql".split(), (DASH, C_BLOCK)),
    **dict.fromkeys("lua hs".split(), (DASH,)),
    **dict.fromkeys("html htm xml xhtml svg md markdown".split(), (HTML,)),
    **dict.fromkeys("vue svelte".split(), (SLASH, C_BLOCK, HTML)),
    "css": (C_BLOCK,),
}
STYLES_BY_NAME = dict.fromkeys("Dockerfile Makefile .gitignore .dockerignore .env".split(), (HASH,))

SNAPSHOT_FILE = "human-review-snapshot"
TAG_COLOURS = {"R": "#FF5F56", "Q": "#3498DB", "N": "#E5C07B", "I": "#98C379"}


@dataclass(frozen=True)
class Marker:
    path: Path
    line: int
    tag: str
    text: str
    strippable: bool


def git(repo: Path, *args: str, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(["git", *args], cwd=repo, env=env, capture_output=True, text=True, errors="surrogateescape")
    if result.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed in {repo}:\n{result.stderr.strip()}")
    return result.stdout


def toplevel(path: str) -> Path:
    return Path(git(Path(path), "rev-parse", "--show-toplevel").strip())


def working_tree(repo: Path) -> str:
    """Tree id of the working tree, untracked files included, built in a throwaway index."""
    index = repo / git(repo, "rev-parse", "--git-path", "index").strip()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_index = Path(tmp) / "index"
        if index.exists():
            shutil.copy(index, tmp_index)
        env = {**os.environ, "GIT_INDEX_FILE": str(tmp_index)}
        git(repo, "add", "-A", env=env)
        return git(repo, "write-tree", env=env).strip()


def head_tree(repo: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "-q", "HEAD^{tree}"], cwd=repo, capture_output=True, text=True
    )
    if result.returncode == 0:
        return result.stdout.strip()
    return git(repo, "hash-object", "-t", "tree", os.devnull).strip()


def added_lines(repo: Path) -> dict[str, set[int]]:
    """Line numbers, per file, of every uncommitted line in the working tree."""
    diff = git(
        repo, "-c", "core.quotePath=false", "diff", "-U0", "-M", "--no-color", "--no-ext-diff",
        "--src-prefix=a/", "--dst-prefix=b/", head_tree(repo), working_tree(repo),
    )
    added: dict[str, set[int]] = {}
    path = None
    lines = iter(diff.split("\n"))
    for line in lines:
        if line.startswith("+++ "):
            path = None if line[4:] == "/dev/null" else line[6:].rstrip("\t")
            continue
        hunk = re.match(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
        if not hunk:
            continue
        old_count = int(hunk[1] or 1)
        start, new_count = int(hunk[2]), int(hunk[3] or 1)
        if path:
            added.setdefault(path, set()).update(range(start, start + new_count))
        # Skip the hunk body, so an added line that itself starts with `+++ ` is not read as a header.
        for _ in range(old_count + new_count):
            next(lines, None)
    return added


def read_lines(file: Path) -> list[str] | None:
    if file.is_symlink() or not file.is_file():
        return None
    data = file.read_bytes()
    if b"\0" in data:
        return None
    return data.decode("utf-8", errors="surrogateescape").split("\n")


def styles_for(file: Path, lines: list[str]) -> tuple[re.Pattern[str], ...] | None:
    """Comment styles for the file, or None when its type is unknown."""
    known = STYLES_BY_NAME.get(file.name) or STYLES_BY_EXT.get(file.suffix.lstrip(".").lower())
    if known:
        return known
    if not file.suffix and lines[0].startswith("#!"):
        return (HASH,)
    return None


def find(line: str, styles: tuple[re.Pattern[str], ...]) -> re.Match[str] | None:
    matches = [m for m in (style.search(line) for style in styles) if m]
    return min(matches, key=lambda m: m.start(), default=None)


def strip_line(line: str, styles: tuple[re.Pattern[str], ...], tags: set[str]) -> str | None:
    """The line without its marker, or None when nothing but the marker was on it."""
    core = line.rstrip("\r")
    match = find(core, styles)
    if not match or match["tag"].lower() not in tags:
        return line
    rest = (core[: match.start()].rstrip() + core[match.end():]).rstrip()
    return rest + line[len(core):] if rest.strip() else None


def scan(repo: Path) -> list[Marker]:
    markers = []
    for rel, numbers in sorted(added_lines(repo).items()):
        file = repo / rel
        lines = read_lines(file)
        if lines is None:
            continue
        styles = styles_for(file, lines)
        for number in sorted(numbers):
            match = find(lines[number - 1].rstrip("\r"), styles or ALL_STYLES)
            if match:
                tag = TAGS[match["tag"].lower()]
                markers.append(Marker(file, number, tag, match["text"].strip(), styles is not None))
    return markers


def strip(repo: Path, tags: set[str]) -> int:
    stripped = 0
    for rel, numbers in added_lines(repo).items():
        file = repo / rel
        lines = read_lines(file)
        styles = styles_for(file, lines) if lines else None
        if not styles:
            continue
        results = [strip_line(line, styles, tags) if n in numbers else line for n, line in enumerate(lines, start=1)]
        changed = sum(1 for old, new in zip(lines, results) if old != new)
        if changed:
            kept = [line for line in results if line is not None]
            file.write_bytes("\n".join(kept).encode("utf-8", errors="surrogateescape"))
        stripped += changed
    return stripped


def snapshot_path(repo: Path) -> Path:
    return Path(git(repo, "rev-parse", "--absolute-git-dir").strip()) / SNAPSHOT_FILE


def write_workspace(repos: list[Path]) -> Path:
    names = [repo.name for repo in repos]
    folders = [
        {"path": str(repo), "name": repo.name if names.count(repo.name) == 1 else f"{repo.parent.name}/{repo.name}"}
        for repo in repos
    ]
    tags = [
        {"tag": f"{word}:", "color": TAG_COLOURS[tag], "strikethrough": False, "underline": False,
         "backgroundColor": "transparent", "bold": tag != "I", "italic": tag == "I"}
        for word, tag in TAGS.items()
    ]
    workspace = {
        "folders": folders,
        "settings": {"scm.alwaysShowRepositories": True, "better-comments.tags": tags},
        "extensions": {"recommendations": ["aaron-bond.better-comments"]},
    }
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "human-review"
    cache.mkdir(parents=True, exist_ok=True)
    suffix = f"-and-{len(repos) - 1}-more" if len(repos) > 1 else ""
    file = cache / f"review-{repos[0].name}{suffix}.code-workspace"
    file.write_text(json.dumps(workspace, indent=2) + "\n")
    return file


def cmd_snapshot(repos: list[Path], _args: argparse.Namespace) -> int:
    for repo in repos:
        snapshot_path(repo).write_text(working_tree(repo) + "\n")
        print(f"snapshot: {repo}")
    return 0


def cmd_open(repos: list[Path], args: argparse.Namespace) -> int:
    cmd_snapshot(repos, args)
    workspace = write_workspace(repos)
    subprocess.run(["code", "-n", str(workspace)], check=True)
    print(f"opened: {workspace}")
    return 0


def cmd_changes(repos: list[Path], _args: argparse.Namespace) -> int:
    for repo in repos:
        file = snapshot_path(repo)
        if not file.exists():
            sys.exit(f"no snapshot for {repo} - run `snapshot` or `open` first")
        diff = git(repo, "diff", "--no-color", "--no-ext-diff", file.read_text().strip(), working_tree(repo))
        print(f"=== {repo}\n{diff}")
    return 0


def print_markers(markers: list[Marker], file=sys.stdout) -> None:
    for m in markers:
        note = "" if m.strippable else "  [unknown file type, not strippable]"
        print(f"{m.path}:{m.line}: {m.tag}: {m.text}{note}", file=file)


def cmd_markers(repos: list[Path], args: argparse.Namespace) -> int:
    wanted = {TAGS[tag] for tag in KINDS[args.kind]}
    print_markers([m for repo in repos for m in scan(repo) if m.tag in wanted])
    return 0


def cmd_strip(repos: list[Path], args: argparse.Namespace) -> int:
    tags = KINDS[args.kind]
    wanted = {TAGS[tag] for tag in tags}
    print(f"stripped {sum(strip(repo, tags) for repo in repos)} marker(s)")
    left = [m for repo in repos for m in scan(repo) if m.tag in wanted]
    if not left:
        return 0
    print("markers left:", file=sys.stderr)
    print_markers(left, file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name, handler, help_text in (
        ("open", cmd_open, "snapshot the repos and open them in one new VS Code window"),
        ("snapshot", cmd_snapshot, "record each repo's working tree as the start of a review round"),
        ("changes", cmd_changes, "diff of everything changed since the snapshot (the reviewer's edits)"),
        ("markers", cmd_markers, "list markers on uncommitted lines"),
        ("strip", cmd_strip, "remove markers from uncommitted lines; exits 1 if any are left"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.set_defaults(handler=handler)
        command.add_argument("repos", nargs="+", metavar="REPO")
        if name == "markers":
            command.add_argument("--kind", choices=list(KINDS), default="all")
        if name == "strip":
            command.add_argument("--kind", choices=["human", "all"], required=True)
    args = parser.parse_args()
    return args.handler([toplevel(repo) for repo in args.repos], args)


if __name__ == "__main__":
    sys.exit(main())
