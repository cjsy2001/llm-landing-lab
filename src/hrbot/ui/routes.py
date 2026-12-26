"""Serving the page (plan.md § Components, § Response headers; research.md R-02, R-06).

`mount_ui` adds `GET /` (index.html) and `/ui/<file>` (the other files of `static/`). Nothing is
built and nothing is read from outside `STATIC_DIR`: Starlette's `StaticFiles` does not follow
symlinks and answers 404 for a path that leaves the directory.

`STATIC_PATHS` is every path the page is served at. `infra/app/main.tf` excludes exactly these
paths from the built-in authentication, and `tests/iac` compares the two lists (D-043).

The header values live here and are set by the app's HTTP middleware (`hrbot.api.app`), so that
an error response of a page path carries them too.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).resolve().parent / "static"
INDEX_FILE = "index.html"
UI_PREFIX = "/ui"


def static_paths(static_dir: Path = STATIC_DIR) -> tuple[str, ...]:
    """`/` and `/ui/<file>` for every file of the directory except index.html, sorted."""
    files = sorted(
        path.name for path in static_dir.iterdir() if path.is_file() and path.name != INDEX_FILE
    )
    return ("/", *(f"{UI_PREFIX}/{name}" for name in files))


STATIC_PATHS: tuple[str, ...] = static_paths()

# No inline script or style in index.html, so the policy needs no hash and no nonce. The page
# names no host: `connect-src 'self'` is the list of hosts it may connect to (FR-012).
CONTENT_SECURITY_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
    "img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
# Responses of `/` and `/ui/*`. `no-cache`: the browser revalidates, so a deploy is picked up.
PAGE_HEADERS: dict[str, str] = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "Cache-Control": "no-cache",
}
# Every response of the app.
COMMON_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def is_page_path(path: str) -> bool:
    """True for `/` and everything under `/ui/`."""
    return path == "/" or path.startswith(f"{UI_PREFIX}/")


def mount_ui(app: FastAPI, *, static_dir: Path = STATIC_DIR) -> None:
    """Add `GET /` and the `/ui` mount to the app."""
    index = static_dir / INDEX_FILE

    @app.get("/", include_in_schema=False)
    def index_page() -> FileResponse:
        return FileResponse(index, media_type="text/html")

    app.mount(UI_PREFIX, StaticFiles(directory=static_dir, follow_symlink=False), name="ui")
