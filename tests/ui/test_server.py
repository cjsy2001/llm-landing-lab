"""The fixture server answers in a real browser (T002)."""

import pytest
from playwright.sync_api import Page

pytestmark = pytest.mark.ui


def test_healthz_in_the_browser(page: Page) -> None:
    page.goto("/healthz")
    assert '"status":"ok"' in page.content()
