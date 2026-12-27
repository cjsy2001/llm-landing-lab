"""Plan assertions (plan.md § CI/CD "Plan assertions"; D-012, D-018).

Two uses:

- In the deploy workflow, on a freshly generated plan, before `terraform apply`:
  `pytest tests/iac --root platform|app --plan-json plan.json [--fallback a014|a018]...`
- In CI, with no option: the same assertions run on the two hand-written fixtures in
  `fixtures/` (all-zero ids), and the cases below prove that each assertion can fail.

A real plan JSON carries the subscription and tenant ids and is never committed.
"""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from hrbot.ui.routes import STATIC_PATHS
from tests.iac.plan_checks import ROOTS, check_plan

FIXTURES = Path(__file__).parent / "fixtures"
SUBSCRIPTION = "/subscriptions/00000000-0000-0000-0000-000000000000"
GROUP = f"{SUBSCRIPTION}/resourceGroups/rg-stf-llm-landing-lab"
ACCOUNT = f"{GROUP}/providers/Microsoft.CognitiveServices/accounts/oai-llmlab-0a1b2c"

Plan = dict[str, Any]


def load(root: str) -> Plan:
    plan: Plan = json.loads((FIXTURES / f"{root}.json").read_text())
    return plan


def changes(plan: Plan, rtype: str) -> list[dict[str, Any]]:
    return [c for c in plan["resource_changes"] if c["mode"] == "managed" and c["type"] == rtype]


def drop(plan: Plan, rtype: str, *, name: str | None = None) -> Plan:
    """The plan without the managed resources of `rtype` (with `name`, only those named so)."""
    plan = copy.deepcopy(plan)
    plan["resource_changes"] = [
        c
        for c in plan["resource_changes"]
        if not (
            c["mode"] == "managed"
            and c["type"] == rtype
            and (name is None or c["change"]["after"].get("name") == name)
        )
    ]
    return plan


def container(plan: Plan) -> dict[str, Any]:
    app = changes(plan, "azurerm_container_app")[0]["change"]["after"]
    found: dict[str, Any] = app["template"][0]["container"][0]
    return found


def set_env(plan: Plan, name: str, value: str) -> None:
    for entry in container(plan)["env"]:
        if entry["name"] == name:
            entry["value"] = value


def known_scope(plan: Plan, scope: str) -> Plan:
    """The plan with every role assignment at a scope that is known at plan time."""
    plan = copy.deepcopy(plan)
    for change in changes(plan, "azurerm_role_assignment"):
        change["change"]["after"]["scope"] = scope
        change["change"]["after_unknown"].pop("scope", None)
    return plan


# ---- the plan under test: --plan-json, or the fixtures --------------------------------------


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    if "plan_case" not in metafunc.fixturenames:
        return
    root = metafunc.config.getoption("--root")
    plan_json = metafunc.config.getoption("--plan-json")
    fallbacks = tuple(metafunc.config.getoption("--fallback"))
    if plan_json:
        if not root:
            raise pytest.UsageError("--plan-json needs --root platform|app")
        cases = [(root, Path(plan_json), fallbacks)]
    else:
        if fallbacks:
            raise pytest.UsageError(
                "--fallback applies to --plan-json; the fixtures have no fallback"
            )
        cases = [(name, FIXTURES / f"{name}.json", ()) for name in ([root] if root else ROOTS)]
    metafunc.parametrize("plan_case", cases, ids=[f"{case[0]}:{case[1].name}" for case in cases])


def test_plan_meets_every_assertion(plan_case: tuple[str, Path, tuple[str, ...]]) -> None:
    root, path, fallbacks = plan_case
    plan = json.loads(path.read_text())
    assert check_plan(root, plan, fallbacks) == []


# ---- every assertion can fail ----------------------------------------------------------------


@pytest.mark.parametrize("root", ROOTS)
def test_an_empty_plan_fails(root: str) -> None:
    assert check_plan(root, {"resource_changes": [], "planned_values": {}})
    assert check_plan(root, {})


@pytest.mark.parametrize(
    ("rtype", "name"),
    [
        ("azurerm_cognitive_account", None),
        ("azurerm_cognitive_deployment", "chat"),
        ("azurerm_cognitive_deployment", "embed"),
        ("azurerm_cognitive_account_rai_policy", None),
        ("azurerm_log_analytics_workspace", None),
        ("azurerm_application_insights", None),
        ("azurerm_container_app_environment", None),
        ("azurerm_user_assigned_identity", None),
        ("azurerm_role_assignment", None),
    ],
)
def test_platform_without_a_required_resource_fails(rtype: str, name: str | None) -> None:
    violations = check_plan("platform", drop(load("platform"), rtype, name=name))
    assert any(rtype in violation for violation in violations), violations


@pytest.mark.parametrize("rtype", ["azurerm_container_app", "azapi_resource"])
def test_app_without_a_required_resource_fails(rtype: str) -> None:
    assert check_plan("app", drop(load("app"), rtype))


def test_a_resource_that_the_plan_deletes_does_not_count() -> None:
    plan = load("platform")
    changes(plan, "azurerm_cognitive_account")[0]["change"]["actions"] = ["delete"]
    assert any("azurerm_cognitive_account" in v for v in check_plan("platform", plan))


def test_platform_with_one_role_assignment_fails() -> None:
    plan = load("platform")
    plan["resource_changes"].remove(changes(plan, "azurerm_role_assignment")[0])
    assert any("role assignment" in v for v in check_plan("platform", plan))


def test_platform_with_a_subscription_scope_role_assignment_fails() -> None:
    assert check_plan("platform", known_scope(load("platform"), ACCOUNT)) == []
    for scope in (SUBSCRIPTION, GROUP, ACCOUNT.replace("rg-stf-llm-landing-lab", "rg-other")):
        violations = check_plan("platform", known_scope(load("platform"), scope))
        assert any("scope" in v for v in violations), scope


def test_platform_with_an_unknown_scope_must_reference_the_account() -> None:
    plan = load("platform")
    assert (
        check_plan("platform", plan) == []
    )  # the fixture: scope unknown, reference to the account
    scope = plan["configuration"]["root_module"]["resources"][0]["expressions"]["scope"]
    scope["references"] = [
        "data.azurerm_resource_group.this.id",
        "data.azurerm_resource_group.this",
    ]
    assert any("scope" in v for v in check_plan("platform", plan))
    plan["configuration"]["root_module"]["resources"] = []
    assert any("scope" in v for v in check_plan("platform", plan))


def test_platform_with_another_role_fails() -> None:
    plan = load("platform")
    changes(plan, "azurerm_role_assignment")[0]["change"]["after"]["role_definition_name"] = (
        "Contributor"
    )
    assert any("role_definition_name" in v for v in check_plan("platform", plan))


@pytest.mark.parametrize(
    "endpoint",
    [
        "oai-llmlab-0a1b2c.openai.azure.com",
        "https://oai-llmlab-0a1b2c.openai.azure.com/",
        "https://oai-llmlab-0a1b2c.openai.azure.com/openai/v1",
        "https://other.openai.azure.com/openai/v1/",
        None,
    ],
)
def test_platform_with_a_wrong_endpoint_output_fails(endpoint: str | None) -> None:
    plan = load("platform")
    if endpoint is None:
        del plan["planned_values"]["outputs"]["openai_endpoint"]
    else:
        plan["planned_values"]["outputs"]["openai_endpoint"]["value"] = endpoint
    assert any("openai_endpoint" in v for v in check_plan("platform", plan))


def test_platform_setting_assertions_fail_on_a_wrong_value() -> None:
    plan = load("platform")
    changes(plan, "azurerm_cognitive_account")[0]["change"]["after"]["local_auth_enabled"] = True
    assert any("local_auth_enabled" in v for v in check_plan("platform", plan))

    plan = load("platform")
    changes(plan, "azurerm_cognitive_deployment")[1]["change"]["after"][
        "version_upgrade_option"
    ] = "OnceNewDefaultVersionAvailable"
    assert any("NoAutoUpgrade" in v for v in check_plan("platform", plan))

    plan = load("platform")
    changes(plan, "azurerm_log_analytics_workspace")[0]["change"]["after"]["daily_quota_gb"] = -1
    assert any("daily_quota_gb" in v for v in check_plan("platform", plan))


@pytest.mark.parametrize("tag", ["project", "spec", "owner", "product_line", "environment"])
@pytest.mark.parametrize(
    ("root", "rtype"),
    [
        ("platform", "azurerm_cognitive_account"),
        ("platform", "azurerm_container_app_environment"),
        ("platform", "azurerm_user_assigned_identity"),
        ("app", "azurerm_container_app"),
    ],
)
def test_a_missing_tag_fails(root: str, rtype: str, tag: str) -> None:
    plan = load(root)
    del changes(plan, rtype)[0]["change"]["after"]["tags"][tag]
    assert any("tag" in v and rtype in v for v in check_plan(root, plan))


def test_a_taggable_resource_without_tags_fails() -> None:
    plan = load("platform")
    changes(plan, "azurerm_application_insights")[0]["change"]["after"]["tags"] = None
    assert any("tag" in v for v in check_plan("platform", plan))


# ---- fallbacks -------------------------------------------------------------------------------


def test_a018_wants_no_app_identity_and_no_role_assignment() -> None:
    plan = drop(drop(load("platform"), "azurerm_user_assigned_identity"), "azurerm_role_assignment")
    assert check_plan("platform", plan, ("a018",)) == []
    assert check_plan("platform", plan)  # without the fallback the same plan fails

    with_role = drop(load("platform"), "azurerm_user_assigned_identity")
    assert any("role assignment" in v for v in check_plan("platform", with_role, ("a018",)))


def test_a014_wants_no_app_identity_but_still_the_role_assignments() -> None:
    plan = drop(load("platform"), "azurerm_user_assigned_identity")
    assert check_plan("platform", plan, ("a014",)) == []
    assert check_plan("platform", drop(plan, "azurerm_role_assignment"), ("a014",))


def test_a014_app_image_is_still_by_digest() -> None:
    plan = load("app")
    container(plan)["image"] = "crllmlab0a1b2c.azurecr.io/llm-landing-lab@sha256:" + "0" * 64
    assert check_plan("app", plan, ("a014",)) == []
    container(plan)["image"] = "crllmlab0a1b2c.azurecr.io/llm-landing-lab:latest"
    assert any("@sha256:" in v for v in check_plan("app", plan, ("a014",)))


def test_an_unknown_fallback_is_refused() -> None:
    with pytest.raises(ValueError, match="a999"):
        check_plan("platform", load("platform"), ("a999",))
    with pytest.raises(ValueError, match="root"):
        check_plan("other", load("platform"))


# ---- app -------------------------------------------------------------------------------------


@pytest.mark.parametrize(("name", "value"), [("ENV", "local"), ("PROVIDER", "stub")])
def test_app_with_a_local_runtime_setting_fails(name: str, value: str) -> None:
    plan = load("app")
    set_env(plan, name, value)
    assert any(name in v for v in check_plan("app", plan))


def test_app_without_the_env_setting_fails() -> None:
    plan = load("app")
    container(plan)["env"] = [e for e in container(plan)["env"] if e["name"] != "ENV"]
    assert any("ENV" in v for v in check_plan("app", plan))


@pytest.mark.parametrize(
    "image", ["ghcr.io/cjsy2001/llm-landing-lab:latest", "ghcr.io/cjsy2001/llm-landing-lab", None]
)
def test_app_image_without_a_digest_fails(image: str | None) -> None:
    plan = load("app")
    container(plan)["image"] = image
    assert any("@sha256:" in v for v in check_plan("app", plan))


@pytest.mark.parametrize(("field", "value"), [("min_replicas", 1), ("max_replicas", 3)])
def test_app_with_other_replica_bounds_fails(field: str, value: int) -> None:
    plan = load("app")
    changes(plan, "azurerm_container_app")[0]["change"]["after"]["template"][0][field] = value
    assert any(field in v for v in check_plan("app", plan))


def test_app_auth_config_must_return_401() -> None:
    plan = load("app")
    auth = changes(plan, "azapi_resource")[0]["change"]["after"]
    auth["body"]["properties"]["globalValidation"]["unauthenticatedClientAction"] = "AllowAnonymous"
    assert any("Return401" in v for v in check_plan("app", plan))

    plan = load("app")
    changes(plan, "azapi_resource")[0]["change"]["after"]["type"] = (
        "Microsoft.App/containerApps@2026-07-01"
    )
    assert any("auth config" in v for v in check_plan("app", plan))


def test_app_auth_config_body_may_be_a_json_string() -> None:
    plan = load("app")
    auth = changes(plan, "azapi_resource")[0]["change"]["after"]
    auth["body"] = json.dumps(auth["body"])
    assert check_plan("app", plan) == []


# --- spec 003: the page's paths and sign-in without a new client or a secret (D-043) -----------


def auth_body(plan: Plan) -> dict[str, Any]:
    body: dict[str, Any] = changes(plan, "azapi_resource")[0]["change"]["after"]["body"]
    return body


def test_app_auth_config_excludes_exactly_the_page_s_paths() -> None:
    excluded = auth_body(load("app"))["properties"]["globalValidation"]["excludedPaths"]
    assert sorted(excluded) == sorted(["/healthz", *STATIC_PATHS])
    assert {"/", "/ui/app.js", "/ui/app.css"} <= set(excluded)


@pytest.mark.parametrize(
    "paths",
    [
        ["/healthz"],
        ["/healthz", "/", "/ui/app.js"],
        ["/healthz", "/", "/ui/app.js", "/ui/app.css", "/v1/session"],
        ["/healthz", "/", "/ui/app.js", "/ui/app.css", "/v1/ask"],
        ["/healthz", "/", "/ui/app.js", "/ui/app.css", "/ui/*"],
        ["/", "/ui/app.js", "/ui/app.css"],
        None,
    ],
)
def test_app_auth_config_with_other_excluded_paths_fails(paths: list[str] | None) -> None:
    plan = load("app")
    auth_body(plan)["properties"]["globalValidation"]["excludedPaths"] = paths
    assert any("excludedPaths" in v for v in check_plan("app", plan))


def _policy(plan: Plan) -> dict[str, Any]:
    entra = auth_body(plan)["properties"]["identityProviders"]["azureActiveDirectory"]
    policy: dict[str, Any] = entra["validation"]["defaultAuthorizationPolicy"]
    return policy


def test_app_auth_config_with_a_third_client_application_fails() -> None:
    plan = load("app")
    _policy(plan)["allowedApplications"].append("11111111-1111-1111-1111-111111111111")
    assert any("allowedApplications" in v for v in check_plan("app", plan))


def test_app_auth_config_without_the_azure_cli_fails() -> None:
    plan = load("app")
    _policy(plan)["allowedApplications"][1] = "11111111-1111-1111-1111-111111111111"
    assert any("allowedApplications" in v for v in check_plan("app", plan))


def test_app_auth_config_without_allowed_applications_fails() -> None:
    plan = load("app")
    del _policy(plan)["allowedApplications"]
    assert any("allowedApplications" in v for v in check_plan("app", plan))


def test_app_auth_config_with_a_client_secret_fails() -> None:
    plan = load("app")
    entra = auth_body(plan)["properties"]["identityProviders"]["azureActiveDirectory"]
    entra["registration"]["clientSecretSettingName"] = "microsoft-provider-authentication-secret"
    assert any("client secret" in v for v in check_plan("app", plan))
