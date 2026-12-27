"""What a Terraform plan of `infra/platform` or `infra/app` must contain (plan.md § CI/CD).

`check_plan(root, plan, fallbacks)` takes the document that `terraform show -json <planfile>`
prints and returns a list of violations; an empty list means the plan may be applied. Each root
has resources it must contain, so the checks never pass on an empty plan.

Only managed resources that exist after the apply count: a resource the plan deletes does not.
Values come from `resource_changes[].change.after`, which holds what is known at plan time;
`after_unknown` marks the rest. On a first apply the OpenAI account's id is unknown, so a role
assignment's scope is checked through the `configuration` block instead (research.md R-18).
"""

import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from hrbot.ui.routes import STATIC_PATHS

ROOTS = ("platform", "app")
FALLBACKS = ("a014", "a018")

RESOURCE_GROUP = "rg-stf-llm-landing-lab"
TAGS = {"project": "llm-landing-lab", "spec": "001"}
# These must be present and not empty. `product_line` and `environment` are required by the
# subscription's tag policies, which also copy them from the resource group onto resources.
PRESENT_TAGS = ("owner", "product_line", "environment")
OPENAI_ROLE = "Cognitive Services OpenAI User"
ACCOUNT_ADDRESS = "azurerm_cognitive_account.openai"

ENDPOINT = re.compile(r"^https://oai-llmlab-[0-9a-f]{6}\.openai\.azure\.com/openai/v1/$")
ACCOUNT_ID = re.compile(
    rf"^/subscriptions/[^/]+/resourceGroups/{RESOURCE_GROUP}"
    r"/providers/Microsoft\.CognitiveServices/accounts/oai-llmlab-[0-9a-f]{6}$",
    re.IGNORECASE,
)
AUTH_CONFIG_TYPE = "Microsoft.App/containerApps/authConfigs@"
# Spec 003 (D-043): the built-in authentication lets through `/healthz` and the page's own
# files, each by its exact path, and nothing else. The list comes from the files that the app
# serves, so a file added to the page without its path in `infra/app/main.tf` fails here.
EXCLUDED_PATHS = ("/healthz", *STATIC_PATHS)
# The clients whose tokens the API accepts: the deploy identity and the Azure CLI, whose public
# id is the one GUID of infra/public-ids.txt. The page adds none (NFR-002).
_GUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.MULTILINE)
PUBLIC_IDS = Path(__file__).resolve().parents[2] / "infra" / "public-ids.txt"
AZURE_CLI_CLIENT_ID = _GUID.findall(PUBLIC_IDS.read_text(encoding="utf-8"))[0]
ALLOWED_APPLICATIONS = 2

Resource = dict[str, Any]


def _managed(plan: dict[str, Any]) -> list[Resource]:
    """The managed resources that exist after the apply."""
    found = []
    for change in plan.get("resource_changes") or []:
        actions = (change.get("change") or {}).get("actions") or []
        if change.get("mode") == "managed" and actions != ["delete"]:
            found.append(change)
    return found


def _after(resource: Resource) -> dict[str, Any]:
    return (resource.get("change") or {}).get("after") or {}


def _unknown(resource: Resource) -> dict[str, Any]:
    return (resource.get("change") or {}).get("after_unknown") or {}


def _of_type(resources: Iterable[Resource], rtype: str) -> list[Resource]:
    return [resource for resource in resources if resource.get("type") == rtype]


def _first(blocks: Any) -> dict[str, Any]:
    """The first block of a nested block list, or an empty dict."""
    if isinstance(blocks, list) and blocks and isinstance(blocks[0], dict):
        return blocks[0]
    return {}


def _check_tags(resources: Iterable[Resource]) -> list[str]:
    """Every resource whose schema has `tags` must carry the five tags.

    `after` lists every argument of the schema (null when unset), so a `tags` key marks a
    taggable resource. azapi resources are skipped: the only one is the auth config, a child
    resource that takes no tags.
    """
    violations = []
    for resource in resources:
        after = _after(resource)
        if "tags" not in after or resource.get("type") == "azapi_resource":
            continue
        tags = after.get("tags") or {}
        for key, value in TAGS.items():
            if tags.get(key) != value:
                violations.append(f"{resource['address']}: tag {key} must be {value!r}")
        for key in PRESENT_TAGS:
            if not tags.get(key):
                violations.append(f"{resource['address']}: tag {key} is missing")
    return violations


def _scope_references_account(plan: dict[str, Any], resource: Resource) -> bool:
    """True if the configuration of this role assignment takes its scope from the account."""
    address = f"{resource.get('type')}.{resource.get('name')}"
    root_module = (plan.get("configuration") or {}).get("root_module") or {}
    for config in root_module.get("resources") or []:
        if config.get("address") == address:
            scope = (config.get("expressions") or {}).get("scope") or {}
            return ACCOUNT_ADDRESS in (scope.get("references") or [])
    return False


def _check_platform(plan: dict[str, Any], fallbacks: tuple[str, ...]) -> list[str]:
    resources = _managed(plan)
    violations = []

    # ---- must contain ----
    accounts = [
        r
        for r in _of_type(resources, "azurerm_cognitive_account")
        if _after(r).get("kind") == "OpenAI"
    ]
    if not accounts:
        violations.append("no azurerm_cognitive_account of kind OpenAI")
    deployments = _of_type(resources, "azurerm_cognitive_deployment")
    for name in ("chat", "embed"):
        if not any(_after(d).get("name") == name for d in deployments):
            violations.append(f"no azurerm_cognitive_deployment named {name}")
    workspaces = _of_type(resources, "azurerm_log_analytics_workspace")
    for rtype, found in (
        (
            "azurerm_cognitive_account_rai_policy",
            _of_type(resources, "azurerm_cognitive_account_rai_policy"),
        ),
        ("azurerm_log_analytics_workspace", workspaces),
        ("azurerm_application_insights", _of_type(resources, "azurerm_application_insights")),
        (
            "azurerm_container_app_environment",
            _of_type(resources, "azurerm_container_app_environment"),
        ),
    ):
        if not found:
            violations.append(f"no {rtype}")

    identities = [
        r
        for r in _of_type(resources, "azurerm_user_assigned_identity")
        if _after(r).get("name") == "id-llmlab-app"
    ]
    if not ({"a014", "a018"} & set(fallbacks)) and not identities:
        violations.append("no azurerm_user_assigned_identity named id-llmlab-app")

    roles = _of_type(resources, "azurerm_role_assignment")
    if "a018" in fallbacks:
        if roles:
            violations.append(
                "fallback a018: the plan must hold no azurerm_role_assignment (role assignment), "
                f"found {len(roles)}"
            )
    elif len(roles) < 2:
        violations.append(
            "at least 2 azurerm_role_assignment resources (role assignment) are required, "
            f"found {len(roles)}"
        )

    # ---- asserted ----
    outputs = (plan.get("planned_values") or {}).get("outputs") or {}
    endpoint = (outputs.get("openai_endpoint") or {}).get("value")
    if not isinstance(endpoint, str) or not ENDPOINT.match(endpoint):
        violations.append(
            "output openai_endpoint must be the v1 base URL "
            f"(https://oai-llmlab-<sfx>.openai.azure.com/openai/v1/), got {endpoint!r}"
        )
    for account in accounts:
        if _after(account).get("local_auth_enabled") is not False:
            violations.append(f"{account['address']}: local_auth_enabled must be false")
    for deployment in deployments:
        if _after(deployment).get("version_upgrade_option") != "NoAutoUpgrade":
            violations.append(
                f"{deployment['address']}: version_upgrade_option must be NoAutoUpgrade"
            )
    for workspace in workspaces:
        if _after(workspace).get("daily_quota_gb") != 0.1:
            violations.append(f"{workspace['address']}: daily_quota_gb must be 0.1")
    for role in roles:
        after = _after(role)
        if after.get("role_definition_name") != OPENAI_ROLE:
            violations.append(f"{role['address']}: role_definition_name must be {OPENAI_ROLE!r}")
        scope = after.get("scope")
        if isinstance(scope, str):
            if not ACCOUNT_ID.match(scope):
                violations.append(
                    f"{role['address']}: scope must be the OpenAI account in {RESOURCE_GROUP}, "
                    f"got {scope!r}"
                )
        elif not (_unknown(role).get("scope") is True and _scope_references_account(plan, role)):
            violations.append(
                f"{role['address']}: scope is unknown and its configuration does not reference "
                f"{ACCOUNT_ADDRESS}"
            )
    return violations + _check_tags(resources)


def _auth_body(resource: Resource) -> dict[str, Any]:
    """The body of an azapi resource: an object, or (older azapi) a JSON string."""
    body = _after(resource).get("body")
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            return {}
    return body if isinstance(body, dict) else {}


def _check_auth_for_the_page(auth: Resource, validation: dict[str, Any]) -> list[str]:
    """Spec 003: exactly the page's paths are excluded, and sign-in adds no client or secret."""
    address = auth["address"]
    violations = []
    excluded = validation.get("excludedPaths")
    if not isinstance(excluded, list) or sorted(excluded) != sorted(EXCLUDED_PATHS):
        violations.append(
            f"{address}: excludedPaths must be exactly {sorted(EXCLUDED_PATHS)}, got {excluded!r}"
        )
    providers = (_auth_body(auth).get("properties") or {}).get("identityProviders") or {}
    entra = providers.get("azureActiveDirectory") or {}
    policy = (entra.get("validation") or {}).get("defaultAuthorizationPolicy") or {}
    applications = policy.get("allowedApplications")
    if (
        not isinstance(applications, list)
        or len(applications) != ALLOWED_APPLICATIONS
        or AZURE_CLI_CLIENT_ID not in applications
    ):
        violations.append(
            f"{address}: allowedApplications must be the deploy identity and the Azure CLI, "
            f"got {len(applications) if isinstance(applications, list) else applications!r} entries"
        )
    secrets = sorted(k for k in entra.get("registration") or {} if k.startswith("clientSecret"))
    if secrets:
        violations.append(f"{address}: sign-in must not use a client secret, found {secrets}")
    return violations


def _check_app(plan: dict[str, Any]) -> list[str]:
    resources = _managed(plan)
    violations = []

    apps = _of_type(resources, "azurerm_container_app")
    if not apps:
        violations.append("no azurerm_container_app")
    for app in apps:
        address = app["address"]
        template = _first(_after(app).get("template"))
        container = _first(template.get("container"))
        env = {entry.get("name"): entry.get("value") for entry in container.get("env") or []}
        for name in ("ENV", "PROVIDER"):
            if env.get(name) != "azure":
                violations.append(
                    f"{address}: container env {name} must be azure, got {env.get(name)!r}"
                )
        image = container.get("image")
        if not isinstance(image, str) or "@sha256:" not in image:
            violations.append(
                f"{address}: the image must be referenced by digest (@sha256:), got {image!r}"
            )
        if template.get("min_replicas") != 0:
            violations.append(
                f"{address}: min_replicas must be 0, got {template.get('min_replicas')!r}"
            )
        if template.get("max_replicas") != 1:
            violations.append(
                f"{address}: max_replicas must be 1, got {template.get('max_replicas')!r}"
            )

    auth_configs = [
        r
        for r in _of_type(resources, "azapi_resource")
        if str(_after(r).get("type", "")).startswith(AUTH_CONFIG_TYPE)
    ]
    if not auth_configs:
        violations.append(f"no auth config (azapi_resource of type {AUTH_CONFIG_TYPE}...)")
    for auth in auth_configs:
        validation = (_auth_body(auth).get("properties") or {}).get("globalValidation") or {}
        action = validation.get("unauthenticatedClientAction")
        if action != "Return401":
            violations.append(
                f"{auth['address']}: unauthenticatedClientAction must be Return401, got {action!r}"
            )
        violations.extend(_check_auth_for_the_page(auth, validation))
    return violations + _check_tags(resources)


def check_plan(root: str, plan: dict[str, Any], fallbacks: Iterable[str] = ()) -> list[str]:
    """The violations of `plan` against what `root` must contain; empty if there are none."""
    chosen = tuple(fallbacks)
    for value in chosen:
        if value not in FALLBACKS:
            raise ValueError(f"unknown fallback {value!r}; known: {', '.join(FALLBACKS)}")
    if root == "platform":
        return _check_platform(plan, chosen)
    if root == "app":
        return _check_app(plan)
    raise ValueError(f"unknown root {root!r}; known: {', '.join(ROOTS)}")
