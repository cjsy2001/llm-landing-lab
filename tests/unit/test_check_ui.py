"""scripts/check_ui.py: the scan of the page's files (FR-011, FR-013, NFR-006, NFR-007, SC-008).

Contract under test, by running the script:

- `--dir <directory>` picks the directory; the default is `src/hrbot/ui/static`;
- a clean set exits 0 and its last line is `check-ui: ok, N files, B bytes`;
- a finding is one line `<file>:<line>: <rule>` and the exit code is 1;
- more than 60000 bytes in total exits 1; a missing directory exits 2.
"""

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CHECK_UI = REPO_ROOT / "scripts" / "check_ui.py"

CLEAN_HTML = """<!doctype html>
<html lang="en">
<head>
  <title>t</title>
  <link rel="stylesheet" href="/ui/app.css">
  <script src="/ui/app.js" defer></script>
</head>
<body><main></main></body>
</html>
"""
CLEAN_JS = '"use strict";\nconst node = document.createElement("p");\nnode.textContent = "x";\n'
CLEAN_CSS = "body { margin: 0; }\n"


def write_page(directory: Path, *, html: str = CLEAN_HTML, js: str = CLEAN_JS) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "index.html").write_text(html, encoding="utf-8")
    (directory / "app.js").write_text(js, encoding="utf-8")
    (directory / "app.css").write_text(CLEAN_CSS, encoding="utf-8")
    return directory


def run(directory: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - the interpreter and a script of this repository
        [sys.executable, str(CHECK_UI), "--dir", str(directory)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_a_clean_page_passes_and_prints_its_size(tmp_path: Path) -> None:
    page = write_page(tmp_path / "static")
    size = sum(path.stat().st_size for path in page.iterdir())
    result = run(page)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip().splitlines()[-1] == f"check-ui: ok, 3 files, {size} bytes"


def test_the_default_directory_is_the_page_of_the_package() -> None:
    result = subprocess.run(  # noqa: S603 - the interpreter and a script of this repository
        [sys.executable, str(CHECK_UI)], capture_output=True, text=True, check=False, cwd=REPO_ROOT
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip().splitlines()[-1].startswith("check-ui: ok, 3 files, ")


@pytest.mark.parametrize(
    "bad_line",
    [
        "node.innerHTML = value;",
        "node.outerHTML = value;",
        'node.insertAdjacentHTML("beforeend", value);',
        "document.write(value);",
        "eval(value);",
        "const f = new Function(value);",
        'localStorage.setItem("k", value);',
        'window.localStorage.getItem("k");',
        'headers.set("Authorization", token);',
        'fetch("https://elsewhere.example/v1/ask");',
        'const img = "http://elsewhere.example/x.png";',
    ],
)
def test_an_unsafe_script_line_fails_and_is_located(tmp_path: Path, bad_line: str) -> None:
    page = write_page(tmp_path / "static", js=CLEAN_JS + "// filler\n" + bad_line + "\n")
    result = run(page)
    assert result.returncode == 1
    assert "app.js:5:" in result.stdout
    assert "check-ui: ok" not in result.stdout


@pytest.mark.parametrize(
    ("needle", "replacement", "line"),
    [
        ('<script src="/ui/app.js" defer></script>', "<script>window.x = 1;</script>", 6),
        (
            '<script src="/ui/app.js" defer></script>',
            '<script src="/ui/app.js">window.x = 1;</script>',
            6,
        ),
        ("<main></main>", '<main style="color: red"></main>', 8),
        ("<main></main>", "<main><style>p { color: red }</style></main>", 8),
        ("<main></main>", '<main><button onclick="go()">x</button></main>', 8),
        ("<main></main>", '<main><img src="x" onerror="go()"></main>', 8),
        (
            '<link rel="stylesheet" href="/ui/app.css">',
            '<link rel="stylesheet" href="https://cdn.example/app.css">',
            5,
        ),
        ("<main></main>", '<main><script src="//cdn.example/lib.js"></script></main>', 8),
    ],
)
def test_unsafe_markup_fails_and_is_located(
    tmp_path: Path, needle: str, replacement: str, line: int
) -> None:
    assert needle in CLEAN_HTML
    page = write_page(tmp_path / "static", html=CLEAN_HTML.replace(needle, replacement))
    result = run(page)
    assert result.returncode == 1
    assert f"index.html:{line}:" in result.stdout


def test_every_finding_is_reported(tmp_path: Path) -> None:
    page = write_page(tmp_path / "static", js="a.innerHTML = b;\neval(c);\n")
    result = run(page)
    assert result.returncode == 1
    assert "app.js:1:" in result.stdout
    assert "app.js:2:" in result.stdout


def test_session_storage_is_allowed(tmp_path: Path) -> None:
    page = write_page(tmp_path / "static", js=CLEAN_JS + 'sessionStorage.setItem("k", "1");\n')
    assert run(page).returncode == 0


def test_a_page_above_the_size_limit_fails(tmp_path: Path) -> None:
    page = write_page(tmp_path / "static", js=CLEAN_JS + "// " + "x" * 60000 + "\n")
    result = run(page)
    assert result.returncode == 1
    assert "60000" in result.stdout


def test_a_missing_directory_exits_2(tmp_path: Path) -> None:
    result = run(tmp_path / "no-such-directory")
    assert result.returncode == 2
