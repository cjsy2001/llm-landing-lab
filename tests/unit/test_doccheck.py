"""scripts/doccheck.py: every command in docs/doctest.yaml runs and every relative link in
README.md and docs/ resolves (SC-011). The checks run on small copies in a temp directory; the
committed manifest is only validated and its links checked, because its commands include
`make test`, which would run this file again."""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCCHECK = REPO_ROOT / "scripts" / "doccheck.py"

MANIFEST = """\
# a comment
commands:
  - id: hello
    chapter: docs/01-one.md
    run: echo hello world
    timeout_seconds: 20
    expect: 'hello \\w+'
"""
CHAPTER = """\
# One

## Try it

```
echo hello world
```

See [the readme](../README.md), [two](02-two.md#a-heading-with-code) and [here](#try-it).
"""
TWO = "# Two\n\n## A heading with `code`\n\nText.\n"
README = "# Lab\n\nRead [one](docs/01-one.md) and <https://example.com/x>.\n"


def repo(tmp_path: Path, **files: str) -> Path:
    content = {
        "README.md": README,
        "docs/01-one.md": CHAPTER,
        "docs/02-two.md": TWO,
        "docs/doctest.yaml": MANIFEST,
        **{name.replace("__", "/"): text for name, text in files.items()},
    }
    for name, text in content.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


def run(*args: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed interpreter and script, test-owned arguments
        [sys.executable, str(DOCCHECK), *map(str, args)],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


def test_a_good_repo_passes_and_reports_what_it_checked(tmp_path: Path) -> None:
    result = run("--root", repo(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "hello: ok" in result.stdout
    assert "commands=1" in result.stdout
    assert "links=4" in result.stdout


def test_a_broken_link_fails_and_is_named(tmp_path: Path) -> None:
    root = repo(tmp_path, **{"docs__01-one.md": CHAPTER.replace("02-two.md", "20-two.md")})
    result = run("--root", root)
    assert result.returncode == 1
    assert "docs/01-one.md" in result.stderr
    assert "20-two.md" in result.stderr


def test_a_missing_heading_anchor_fails(tmp_path: Path) -> None:
    root = repo(tmp_path, **{"docs__02-two.md": "# Two\n\n## Another heading\n"})
    result = run("--root", root, "--links-only")
    assert result.returncode == 1
    assert "#a-heading-with-code" in result.stderr


def test_a_link_out_of_the_repository_fails(tmp_path: Path) -> None:
    root = repo(tmp_path / "repo", **{"README.md": README + "[out](../secret.md)\n"})
    (tmp_path / "secret.md").write_text("x", encoding="utf-8")
    assert run("--root", root, "--links-only").returncode == 1


def test_links_in_code_blocks_and_external_links_are_not_checked(tmp_path: Path) -> None:
    extra = (
        "\n```\n[not a link](missing.md)\n```\n\n`[inline](missing.md)` [web](https://x.test/a)\n"
    )
    root = repo(tmp_path, **{"README.md": README + extra})
    result = run("--root", root, "--links-only")
    assert result.returncode == 0, result.stderr


def test_a_command_that_fails_fails_the_check(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        **{
            "docs__doctest.yaml": MANIFEST.replace("echo hello world", "echo hello world; false"),
            "docs__01-one.md": CHAPTER.replace("echo hello world", "echo hello world; false"),
        },
    )
    result = run("--root", root)
    assert result.returncode == 1
    assert "hello" in result.stderr and "exit" in result.stderr


def test_output_that_does_not_match_fails(tmp_path: Path) -> None:
    root = repo(tmp_path, **{"docs__doctest.yaml": MANIFEST.replace("hello \\w+", "goodbye")})
    result = run("--root", root)
    assert result.returncode == 1
    assert "goodbye" in result.stderr


def test_a_command_over_its_timeout_fails(tmp_path: Path) -> None:
    slow = MANIFEST.replace("echo hello world", "sleep 30").replace("20", "1")
    root = repo(
        tmp_path,
        **{
            "docs__doctest.yaml": slow,
            "docs__01-one.md": CHAPTER.replace("echo hello world", "sleep 30"),
        },
    )
    result = run("--root", root)
    assert result.returncode == 1
    assert "timeout" in result.stderr


def test_a_command_that_is_not_in_its_chapter_fails_without_running(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    manifest = MANIFEST.replace("echo hello world", f"touch {marker}")
    result = run("--root", repo(tmp_path, **{"docs__doctest.yaml": manifest}))
    assert result.returncode == 1
    assert "verbatim" in result.stderr
    assert not marker.exists()


def test_a_manifest_that_cannot_be_read_strictly_fails_closed(tmp_path: Path) -> None:
    cases = {
        "missing field": MANIFEST.replace("    timeout_seconds: 20\n", ""),
        "unknown field": MANIFEST + "    shell: zsh\n",
        "duplicate id": MANIFEST + MANIFEST.split("commands:\n")[1],
        "bad pattern": MANIFEST.replace("hello \\w+", "hello ("),
        "bad timeout": MANIFEST.replace("20", "soon"),
        "no commands": "commands:\n",
        "other yaml": MANIFEST + "other:\n  - x\n",
    }
    for name, manifest in cases.items():
        root = repo(tmp_path / name.replace(" ", "-"), **{"docs__doctest.yaml": manifest})
        assert run("--root", root).returncode == 1, name
    missing = repo(tmp_path / "none")
    (missing / "docs" / "doctest.yaml").unlink()
    assert run("--root", missing).returncode == 1


def test_only_runs_the_named_command(tmp_path: Path) -> None:
    second = "  - id: second\n    chapter: docs/01-one.md\n    run: echo hello world\n"
    second += "    timeout_seconds: 20\n    expect: 'hello'\n"
    root = repo(tmp_path, **{"docs__doctest.yaml": MANIFEST + second})
    result = run("--root", root, "--only", "second")
    assert result.returncode == 0, result.stderr
    assert "second: ok" in result.stdout and "hello: ok" not in result.stdout
    assert run("--root", root, "--only", "nothing").returncode == 1


def test_the_committed_manifest_and_links_are_valid() -> None:
    result = run("--links-only")
    assert result.returncode == 0, result.stdout + result.stderr
