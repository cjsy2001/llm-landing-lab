#!/usr/bin/env python3
"""Documentation tests (SC-011): every command in docs/doctest.yaml runs, and every relative
link in README.md and docs/*.md resolves.

    python scripts/doccheck.py [--links-only] [--only ID] [--root DIR]

Order: the manifest is read and validated, the links are checked, and only then are the commands
run, from the repository root, one after the other. A command passes when it ends with exit
code 0 inside its timeout and its output (stdout plus stderr) matches its `expect` pattern.

`--links-only` validates the manifest and checks the links, and runs no command. `--only ID`
runs one command. `--root DIR` checks another tree (the tests use it).

Links: a relative link must point at a file or directory inside the repository. A link with a
`#fragment` into a Markdown file must name a heading of that file, by the slug GitHub gives it.
Links with a scheme (`https:`, `mailto:`) and links inside code are not checked.

The manifest is read by a strict reader for the one shape it has (see docs/doctest.yaml); the
project has no YAML library and this script uses the standard library only. Anything the reader
does not know exits 1.

Fails closed: any failure exits 1, and so does a manifest without commands.
"""

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = Path("docs") / "doctest.yaml"
FIELDS = ("id", "chapter", "run", "timeout_seconds", "expect")
MAX_TIMEOUT_SECONDS = 1800
TAIL_LINES = 15

FENCE = re.compile(r"^\s{0,3}(```|~~~)")
INLINE_CODE = re.compile(r"`[^`\n]*`")
LINK = re.compile(r"\[[^\]\n]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"\n]*\")?\s*\)")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
MD_LINK_TEXT = re.compile(r"\[([^\]]*)\]\([^)]*\)")


class DocError(Exception):
    """The manifest cannot be used."""


@dataclass(frozen=True)
class Command:
    id: str
    chapter: str
    run: str
    timeout_seconds: int
    expect: str


# ---- manifest ---------------------------------------------------------------------------------


def scalar(text: str, where: str) -> str:
    """A plain YAML scalar, or a single-quoted one (`''` is a quote). Nothing else is read."""
    text = text.strip()
    if text.startswith("'"):
        if len(text) < 2 or not text.endswith("'") or "'" in text[1:-1].replace("''", ""):
            raise DocError(f"{where}: bad single-quoted value")
        return text[1:-1].replace("''", "'")
    if not text or text[0] in '"[{|>&*!%@`' or " #" in text or text.endswith(":"):
        raise DocError(f"{where}: value not supported by the manifest reader: {text!r}")
    return text


def read_manifest(path: Path) -> list[Command]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise DocError(f"{path}: cannot read the manifest: {error}") from error
    entries: list[dict[str, str]] = []
    seen_commands = False
    for number, raw in enumerate(lines, start=1):
        where = f"{path}:{number}"
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw == "commands:" and not seen_commands:
            seen_commands = True
            continue
        if not seen_commands:
            raise DocError(f"{where}: expected `commands:` first")
        if raw.startswith("  - "):
            entries.append({})
            body = raw[4:]
        elif raw.startswith("    ") and not raw.startswith("     ") and entries:
            body = raw[4:]
        else:
            raise DocError(f"{where}: line not supported by the manifest reader")
        key, separator, value = body.partition(": ")
        if not separator or key not in FIELDS:
            raise DocError(f"{where}: expected one of {', '.join(FIELDS)}")
        if key in entries[-1]:
            raise DocError(f"{where}: `{key}` is given twice")
        entries[-1][key] = scalar(value, where)
    if not entries:
        raise DocError(f"{path}: no commands")
    commands: list[Command] = []
    ids: set[str] = set()
    for entry in entries:
        name = entry.get("id", "?")
        missing = [field for field in FIELDS if field not in entry]
        if missing:
            raise DocError(f"{path}: command {name}: missing {', '.join(missing)}")
        if name in ids:
            raise DocError(f"{path}: command id {name} is used twice")
        ids.add(name)
        if not entry["timeout_seconds"].isdigit():
            raise DocError(f"{path}: command {name}: timeout_seconds is not a whole number")
        timeout = int(entry["timeout_seconds"])
        if not 0 < timeout <= MAX_TIMEOUT_SECONDS:
            raise DocError(
                f"{path}: command {name}: timeout_seconds must be 1..{MAX_TIMEOUT_SECONDS}"
            )
        try:
            re.compile(entry["expect"])
        except re.error as error:
            raise DocError(f"{path}: command {name}: bad expect pattern: {error}") from error
        commands.append(Command(name, entry["chapter"], entry["run"], timeout, entry["expect"]))
    return commands


def check_manifest(root: Path, commands: list[Command]) -> list[str]:
    """Each command must appear verbatim in the chapter that documents it."""
    failures = []
    for command in commands:
        chapter = (root / command.chapter).resolve()
        if not chapter.is_relative_to(root) or not chapter.is_file():
            failures.append(f"command {command.id}: chapter {command.chapter} does not exist")
        elif command.run not in chapter.read_text(encoding="utf-8"):
            failures.append(
                f"command {command.id}: `{command.run}` is not verbatim in {command.chapter}"
            )
    return failures


# ---- links ------------------------------------------------------------------------------------


def prose_lines(text: str) -> list[tuple[int, str]]:
    """The lines outside fenced code blocks, with inline code removed."""
    result = []
    fence = ""
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE.match(line)
        if match:
            if not fence:
                fence = match.group(1)
            elif match.group(1) == fence:
                fence = ""
            continue
        if not fence:
            result.append((number, INLINE_CODE.sub("", line)))
    return result


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading: lower case, punctuation dropped, spaces to hyphens."""
    text = MD_LINK_TEXT.sub(r"\1", heading).replace("`", "").strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(path: Path) -> set[str]:
    found: set[str] = set()
    counts: dict[str, int] = {}
    fence = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        match = FENCE.match(line)
        if match:
            if not fence:
                fence = match.group(1)
            elif match.group(1) == fence:
                fence = ""
            continue
        heading = None if fence else HEADING.match(line)
        if heading:
            base = slug(heading.group(1))
            seen = counts.get(base, 0)
            counts[base] = seen + 1
            found.add(base if seen == 0 else f"{base}-{seen}")
    return found


def doc_files(root: Path) -> list[Path]:
    files = sorted((root / "docs").glob("*.md")) if (root / "docs").is_dir() else []
    readme = root / "README.md"
    return ([readme] if readme.is_file() else []) + files


def check_links(root: Path) -> tuple[int, list[str]]:
    checked = 0
    failures = []
    for path in doc_files(root):
        shown = path.relative_to(root).as_posix()
        for number, line in prose_lines(path.read_text(encoding="utf-8")):
            for target in LINK.findall(line):
                if SCHEME.match(target) or target.startswith("//"):
                    continue
                checked += 1
                where = f"{shown}:{number}: link `{target}`"
                file_part, _, fragment = target.partition("#")
                destination = (path.parent / file_part).resolve() if file_part else path
                if not destination.is_relative_to(root):
                    failures.append(f"{where} points outside the repository")
                elif not destination.exists():
                    failures.append(f"{where} does not exist")
                elif (
                    fragment
                    and destination.suffix == ".md"
                    and destination.is_file()
                    and fragment.lower() not in anchors(destination)
                ):
                    failures.append(f"{where}: no heading for #{fragment}")
    return checked, failures


# ---- commands ---------------------------------------------------------------------------------


def run_command(root: Path, command: Command) -> str | None:
    """Run one command; None when it passes, else the reason with the end of its output."""
    try:
        done = subprocess.run(  # noqa: S603 - the command line comes from the committed manifest
            ["bash", "-c", command.run],  # noqa: S607 - bash from the PATH, as the reader's shell
            cwd=root,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=command.timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return f"timeout after {command.timeout_seconds} s"
    except OSError as error:
        return f"cannot start: {error}"
    output = done.stdout + done.stderr
    tail = "\n".join(f"    {line}" for line in output.splitlines()[-TAIL_LINES:])
    if done.returncode != 0:
        return f"exit code {done.returncode}\n{tail}"
    if not re.search(command.expect, output):
        return f"output does not match /{command.expect}/\n{tail}"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the documented commands and check the links.")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="the tree to check")
    parser.add_argument("--links-only", action="store_true", help="run no command")
    parser.add_argument("--only", metavar="ID", help="run this one command")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        commands = read_manifest(root / MANIFEST)
    except DocError as error:
        print(f"doccheck: FAIL: {error}", file=sys.stderr)
        return 1
    links, failures = check_links(root)
    failures = check_manifest(root, commands) + failures
    if args.only is not None and args.only not in {command.id for command in commands}:
        failures.append(f"--only {args.only}: no such command id")
    if failures:
        for failure in failures:
            print(f"doccheck: FAIL: {failure}", file=sys.stderr)
        return 1
    ran = 0
    if not args.links_only:
        for command in commands:
            if args.only is not None and command.id != args.only:
                continue
            print(f"doccheck: {command.id}: running `{command.run}`", flush=True)
            reason = run_command(root, command)
            if reason is not None:
                print(f"doccheck: FAIL: command {command.id}: {reason}", file=sys.stderr)
                return 1
            ran += 1
            print(f"doccheck: {command.id}: ok", flush=True)
    print(f"doccheck: ok commands={ran} of {len(commands)} links={links}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
