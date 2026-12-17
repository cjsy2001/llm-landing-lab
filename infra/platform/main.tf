# infra/platform: everything that must exist before the index can be built and the image pushed
# (plan.md § Azure resources; research.md R-10, R-15). State key: platform.tfstate.

data "azurerm_resource_group" "this" {
  name = var.resource_group_name
}

# Created by scripts/bootstrap.sh.
data "azurerm_user_assigned_identity" "deploy" {
  name                = "id-llmlab-deploy"
  resource_group_name = data.azurerm_resource_group.this.name
}

locals {
  # Both roots and the bootstrap script compute the same suffix from the resource group id (R-10).
  sfx          = substr(sha1(data.azurerm_resource_group.this.id), 0, 6)
  location     = data.azurerm_resource_group.this.location
  account_name = "oai-llmlab-${local.sfx}"

  tags = {
    project = "llm-landing-lab"
    spec    = "001"
    owner   = var.owner
    # Required by the subscription's tag policies. Without them here the policy copies them
    # from the resource group and every later plan shows a tag difference.
    product_line = var.product_line
    environment  = var.environment
  }

  # Fallback switch: with a014 or a018 the bootstrap script creates the app identity; with
  # a018 it also makes every role assignment.
  app_identity_from_bootstrap = contains(var.fallbacks, "a014") || contains(var.fallbacks, "a018")
  roles_from_bootstrap        = contains(var.fallbacks, "a018")

  app_identity_principal_id = (
    local.app_identity_from_bootstrap
    ? data.azurerm_user_assigned_identity.app[0].principal_id
    : azurerm_user_assigned_identity.app[0].principal_id
  )

  # Who may call the OpenAI account (R-15, D-012): the app, the deploy job (it embeds the
  # corpus) and, optionally, the person who runs the eval.
  openai_users = local.roles_from_bootstrap ? {} : merge(
    {
      app    = { principal_id = local.app_identity_principal_id, principal_type = "ServicePrincipal" }
      deploy = { principal_id = data.azurerm_user_assigned_identity.deploy.principal_id, principal_type = "ServicePrincipal" }
    },
    var.eval_principal_object_id == "" ? {} : {
      eval = { principal_id = var.eval_principal_object_id, principal_type = "User" }
    },
  )
}

# ---- Azure OpenAI ----------------------------------------------------------------------------

resource "azurerm_cognitive_account" "openai" {
  name                  = local.account_name
  resource_group_name   = data.azurerm_resource_group.this.name
  location              = local.location
  kind                  = "OpenAI"
  sku_name              = "S0"
  custom_subdomain_name = local.account_name

  # No API keys: every caller uses an Entra identity.
  local_auth_enabled = false
  # Public network on (plan.md): access is by Entra role only, and a private endpoint would add
  # a standing cost.
  public_network_access_enabled = true

  tags = local.tags
}

# The default filters, plus detection of attacks hidden in documents (A-009).
resource "azurerm_cognitive_account_rai_policy" "filter" {
  name                 = "llmlab-filter"
  cognitive_account_id = azurerm_cognitive_account.openai.id
  base_policy_name     = "Microsoft.DefaultV2"

  dynamic "content_filter" {
    for_each = [
      for pair in setproduct(["Hate", "Sexual", "Violence", "Selfharm"], ["Prompt", "Completion"]) :
      { name = pair[0], source = pair[1] }
    ]
    content {
      name               = content_filter.value.name
      source             = content_filter.value.source
      filter_enabled     = true
      block_enabled      = true
      severity_threshold = "Medium"
    }
  }

  content_filter {
    name           = "Jailbreak"
    source         = "Prompt"
    filter_enabled = true
    block_enabled  = true
  }

  content_filter {
    name           = "Indirect Attack"
    source         = "Prompt"
    filter_enabled = true
    block_enabled  = true
  }

  dynamic "content_filter" {
    for_each = ["Protected Material Text", "Protected Material Code"]
    content {
      name           = content_filter.value
      source         = "Completion"
      filter_enabled = true
      block_enabled  = true
    }
  }

  tags = local.tags
}

resource "azurerm_cognitive_deployment" "chat" {
  name                   = "chat"
  cognitive_account_id   = azurerm_cognitive_account.openai.id
  version_upgrade_option = "NoAutoUpgrade"
  rai_policy_name        = azurerm_cognitive_account_rai_policy.filter.name

  model {
    format  = "OpenAI"
    name    = "gpt-5.4-mini"
    version = "2026-03-17"
  }

  sku {
    name     = "GlobalStandard"
    capacity = var.chat_capacity
  }
}

resource "azurerm_cognitive_deployment" "embed" {
  name                   = "embed"
  cognitive_account_id   = azurerm_cognitive_account.openai.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = "text-embedding-3-small"
    version = "1"
  }

  sku {
    name     = "GlobalStandard"
    capacity = var.embed_capacity
  }

  # The service changes one deployment of an account at a time.
  depends_on = [azurerm_cognitive_deployment.chat]
}

# ---- Logs and telemetry ----------------------------------------------------------------------

resource "azurerm_log_analytics_workspace" "this" {
  name                = "log-llmlab"
  resource_group_name = data.azurerm_resource_group.this.name
  location            = local.location
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = 0.1

  tags = local.tags
}

resource "azurerm_application_insights" "this" {
  name                = "appi-llmlab"
  resource_group_name = data.azurerm_resource_group.this.name
  location            = local.location
  workspace_id        = azurerm_log_analytics_workspace.this.id
  application_type    = "web"

  tags = local.tags
}

# ---- Container Apps environment (consumption only) -------------------------------------------

resource "azurerm_container_app_environment" "this" {
  name                       = "cae-llmlab"
  resource_group_name        = data.azurerm_resource_group.this.name
  location                   = local.location
  logs_destination           = "log-analytics"
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id

  tags = local.tags
}

# ---- The app's identity and the data-plane role ----------------------------------------------

resource "azurerm_user_assigned_identity" "app" {
  count = local.app_identity_from_bootstrap ? 0 : 1

  name                = "id-llmlab-app"
  resource_group_name = data.azurerm_resource_group.this.name
  location            = local.location

  tags = local.tags
}

data "azurerm_user_assigned_identity" "app" {
  count = local.app_identity_from_bootstrap ? 1 : 0

  name                = "id-llmlab-app"
  resource_group_name = data.azurerm_resource_group.this.name
}

resource "azurerm_role_assignment" "openai_user" {
  for_each = local.openai_users

  scope                = azurerm_cognitive_account.openai.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = each.value.principal_id
  principal_type       = each.value.principal_type
  # An identity created in this apply may not have replicated in Entra yet.
  skip_service_principal_aad_check = each.value.principal_type == "ServicePrincipal"
}
