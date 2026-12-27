"""The page's routes and the response headers.

plan.md § Response headers; FR-005, FR-012, SC-004.
"""

from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from hrbot.api.app import create_app
from hrbot.config import Settings

POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
    "img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
PAGE_PATHS = ("/", "/ui/app.js", "/ui/app.css")


@pytest.fixture
def routes() -> ModuleType:
    """`hrbot.ui.routes`, imported per test so that each test fails alone before it exists."""
    import hrbot.ui.routes

    return hrbot.ui.routes


@pytest.fixture
def client(corpus_index: Path) -> Iterator[TestClient]:
    with TestClient(create_app(Settings(index_path=corpus_index))) as test_client:
        yield test_client


# --- the page's files -------------------------------------------------------------------


def test_index_is_served_at_the_root(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<main" in response.text


@pytest.mark.parametrize(
    ("path", "content_type"),
    [("/ui/app.js", "javascript"), ("/ui/app.css", "text/css")],
)
def test_script_and_style_are_served(client: TestClient, path: str, content_type: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert content_type in response.headers["content-type"]


def test_index_has_no_inline_script_or_style(routes: ModuleType) -> None:
    html = (routes.STATIC_DIR / "index.html").read_text(encoding="utf-8")
    assert '<script src="/ui/app.js"' in html
    assert '<link rel="stylesheet" href="/ui/app.css"' in html
    assert "<style" not in html
    assert " style=" not in html
    assert html.count("<script") == 1


@pytest.mark.parametrize(
    "path",
    ["/ui/%2e%2e/__init__.py", "/ui/..%2f__init__.py", "/ui/%2e%2e/%2e%2e/config.py", "/ui/"],
)
def test_nothing_outside_the_static_directory_is_served(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_a_symlink_is_not_followed(routes: ModuleType, tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("not for the browser", encoding="utf-8")
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<main></main>", encoding="utf-8")
    (static / "app.js").write_text("", encoding="utf-8")
    (static / "link.txt").symlink_to(outside)
    app = FastAPI()
    routes.mount_ui(app, static_dir=static)
    with TestClient(app) as test_client:
        assert test_client.get("/ui/app.js").status_code == 200
        assert test_client.get("/ui/link.txt").status_code == 404


def test_static_paths_lists_the_served_files(routes: ModuleType) -> None:
    files = sorted(
        f"/ui/{path.name}"
        for path in routes.STATIC_DIR.iterdir()
        if path.is_file() and path.name != "index.html"
    )
    assert list(routes.STATIC_PATHS) == ["/", *files]
    assert set(PAGE_PATHS) <= set(routes.STATIC_PATHS)


# --- headers ----------------------------------------------------------------------------


@pytest.mark.parametrize("path", PAGE_PATHS)
def test_page_responses_carry_the_policy(client: TestClient, path: str) -> None:
    response = client.get(path)
    policy = response.headers["content-security-policy"]
    assert policy == POLICY
    assert "unsafe-inline" not in policy
    assert "unsafe-eval" not in policy
    assert "frame-ancestors 'none'" in policy
    assert response.headers["cache-control"] == "no-cache"


def test_the_policy_constant_is_the_plan_s(routes: ModuleType) -> None:
    assert routes.CONTENT_SECURITY_POLICY == POLICY


@pytest.mark.parametrize("path", ["/", "/ui/app.js", "/healthz", "/no-such-path", "/docs"])
def test_every_response_carries_nosniff_and_referrer_policy(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["x-request-id"]


def test_ask_responses_carry_nosniff_and_referrer_policy(client: TestClient) -> None:
    answered = client.post("/v1/ask", json={"question": "How many days of parental leave?"})
    invalid = client.post("/v1/ask", json={"question": ""})
    assert (answered.status_code, invalid.status_code) == (200, 422)
    for response in (answered, invalid):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["referrer-policy"] == "no-referrer"


@pytest.mark.parametrize("path", ["/docs", "/healthz", "/openapi.json"])
def test_other_responses_carry_no_policy(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert "content-security-policy" not in response.headers
