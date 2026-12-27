"""US2 Sign in: what the page does with the answer of `GET /v1/session` (plan.md § Sign-in flow).

The platform's endpoints (`/.auth/login/aad`, `/.auth/logout`) do not exist locally, so they are
answered here by a stub page. Sign-in itself needs a person in Entra ID and is the owner's check
(SC-006); these tests fix the page's side of it.
"""

import json

import pytest
from playwright.sync_api import Page, Route, expect

from tests.ui.messages import message

pytestmark = pytest.mark.ui

LOGIN_PATH = "/.auth/login/aad?post_login_redirect_uri=/"
LOGOUT_PATH = "/.auth/logout"
MARKER = "hrbot.signin"
CANONICAL = "How many days of parental leave do I get?"


class Platform:
    """Stands in for the built-in authentication: a fixed session status and a sign-in page."""

    def __init__(self, page: Page, status: int, *, platform_header: bool = False) -> None:
        self.status = status
        self.platform_header = platform_header
        self.login_urls: list[str] = []
        page.route("**/v1/session", self._session)
        page.route("**/.auth/login/**", self._login)

    def _session(self, route: Route) -> None:
        headers = {"X-HRBot-Auth": "platform"} if self.platform_header else {}
        route.fulfill(status=self.status, headers=headers, body="")

    def _login(self, route: Route) -> None:
        self.login_urls.append(route.request.url)
        route.fulfill(
            status=200, content_type="text/html", body="<title>stub sign-in</title><p>stub</p>"
        )


def storage_keys(page: Page, store: str = "sessionStorage") -> list[str]:
    keys: list[str] = page.evaluate(f"Object.keys(window.{store})")
    return keys


def test_without_a_session_the_browser_goes_to_sign_in_once(page: Page, base_url: str) -> None:
    platform = Platform(page, 401)
    page.goto("/")
    page.wait_for_url(base_url + LOGIN_PATH)
    assert platform.login_urls == [base_url + LOGIN_PATH]

    # Back on the page in the same tab, still without a session: no second automatic redirect.
    page.goto("/")
    expect(page.locator("#status")).to_have_text(message("SIGN_IN"))
    sign_in = page.locator("#sign-in")
    expect(sign_in).to_be_visible()
    expect(sign_in).to_have_text("Sign in")
    assert sign_in.get_attribute("href") == LOGIN_PATH
    expect(page.locator("#send")).to_be_disabled()
    assert page.url == base_url + "/"
    assert len(platform.login_urls) == 1
    assert storage_keys(page) == [MARKER]


def test_the_sign_in_link_starts_sign_in(page: Page, base_url: str) -> None:
    platform = Platform(page, 401)
    page.add_init_script(f"sessionStorage.setItem({json.dumps(MARKER)}, '1')")
    page.goto("/")
    page.locator("#sign-in").click()
    page.wait_for_url(base_url + LOGIN_PATH)
    assert len(platform.login_urls) == 1


def test_an_account_that_is_not_allowed_gets_a_message(page: Page, base_url: str) -> None:
    platform = Platform(page, 403)
    page.goto("/")
    alert = page.locator("#status")
    expect(alert).to_have_text(message("SESSION_FORBIDDEN"))
    assert "may not use" in message("SESSION_FORBIDDEN")
    expect(page.locator("#send")).to_be_disabled()
    expect(page.locator("#sign-in")).to_be_hidden()
    assert page.url == base_url + "/"
    assert platform.login_urls == []


def test_a_platform_session_shows_the_form_and_sign_out(page: Page) -> None:
    # No marker in this tab: a second tab of a signed-in browser.
    platform = Platform(page, 204, platform_header=True)
    page.goto("/")
    sign_out = page.locator("#sign-out")
    expect(sign_out).to_be_visible()
    expect(sign_out).to_have_text("Sign out")
    assert sign_out.get_attribute("href") == LOGOUT_PATH
    expect(page.locator("#send")).to_be_enabled()
    expect(page.locator("#question")).to_be_enabled()
    expect(page.locator("#sign-in")).to_be_hidden()
    assert storage_keys(page) == []
    assert platform.login_urls == []


def test_a_local_run_shows_the_form_and_no_sign_out(page: Page) -> None:
    # The real local server: 204 without the platform header.
    page.goto("/")
    expect(page.locator("#send")).to_be_enabled()
    expect(page.locator("#sign-out")).to_be_hidden()
    expect(page.locator("#sign-in")).to_be_hidden()
    assert storage_keys(page) == []


def test_a_401_from_ask_clears_the_marker_and_offers_sign_in(page: Page, base_url: str) -> None:
    platform = Platform(page, 204, platform_header=True)
    page.route(
        "**/v1/ask",
        lambda route: route.fulfill(
            status=401, content_type="application/json", body='{"detail":"unauthenticated"}'
        ),
    )
    page.goto("/")
    page.evaluate(f"sessionStorage.setItem({json.dumps(MARKER)}, '1')")
    page.locator("#question").fill(CANONICAL)
    page.locator("#send").click()

    expect(page.locator("#status")).to_have_text(message("SIGN_IN"))
    expect(page.locator("#sign-in")).to_be_visible()
    expect(page.locator("#question")).to_have_value(CANONICAL)
    expect(page.locator("#conversation .turn")).to_have_count(0)
    assert "unauthenticated" not in page.locator("body").inner_text()
    assert storage_keys(page) == []
    assert page.url == base_url + "/"
    assert platform.login_urls == []


def test_a_session_check_that_fails_says_so(page: Page) -> None:
    platform = Platform(page, 500)
    page.goto("/")
    expect(page.locator("#status")).to_have_text(message("SESSION_FAILED"))
    expect(page.locator("#send")).to_be_disabled()
    assert platform.login_urls == []


def test_the_page_stores_nothing_but_the_marker(page: Page) -> None:
    Platform(page, 401)
    page.add_init_script(f"sessionStorage.setItem({json.dumps(MARKER)}, '1')")
    page.goto("/")
    expect(page.locator("#sign-in")).to_be_visible()
    assert storage_keys(page) == [MARKER]
    assert page.evaluate(f"sessionStorage.getItem({json.dumps(MARKER)})") == "1"
    assert storage_keys(page, "localStorage") == []
    assert page.context.cookies() == []
