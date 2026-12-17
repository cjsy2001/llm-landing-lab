# infra/app: the container app and its auth config (plan.md § Azure resources; research.md R-05).
# State key: app.tfstate. The platform resources are found by name, so the two roots share no
# state and apply in a real order: platform, image, app.

data "azurerm_client_config" "current" {}

data "azurerm_resource_group" "this" {
  name = var.resource_group_name
}

locals {
  # The same suffix as in infra/platform and scripts/bootstrap.sh (R-10).
  sfx = substr(sha1(data.azurerm_resource_group.this.id), 0, 6)

  tags = {
    project = "llm-landing-lab"
    spec    = "001"
    owner   = var.owner
    # Required by the subscription's tag policies. Without them here the policy copies them
    # from the resource group and every later plan shows a tag difference.
    product_line = var.product_line
    environment  = var.environment
  }

  # Fallback a014: the image is pulled from the Azure Container Registry that the bootstrap
  # script created, with the app identity. The digest is the same as on GHCR.
  use_acr      = contains(var.fallbacks, "a014")
  acr_server   = "crllmlab${local.sfx}.azurecr.io"
  image_source = local.use_acr ? "${local.acr_server}/llm-landing-lab" : var.image_repository

  # The Azure CLI's public client id, read from the one file that may hold it.
  azure_cli_client_id = regex("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", file("${path.module}/../public-ids.txt"))
}

data "azurerm_container_app_environment" "this" {
  name                = "cae-llmlab"
  resource_group_name = data.azurerm_resource_group.this.name
}

data "azurerm_user_assigned_identity" "app" {
  name                = "id-llmlab-app"
  resource_group_name = data.azurerm_resource_group.this.name
}

data "azurerm_user_assigned_identity" "deploy" {
  name                = "id-llmlab-deploy"
  resource_group_name = data.azurerm_resource_group.this.name
}

data "azurerm_application_insights" "this" {
  name                = "appi-llmlab"
  resource_group_name = data.azurerm_resource_group.this.name
}

data "azurerm_cognitive_account" "openai" {
  name                = "oai-llmlab-${local.sfx}"
  resource_group_name = data.azurerm_resource_group.this.name
}

resource "azurerm_container_app" "api" {
  name                         = "ca-llmlab-api"
  resource_group_name          = data.azurerm_resource_group.this.name
  container_app_environment_id = data.azurerm_container_app_environment.this.id
  revision_mode                = "Single"

  identity {
    type         = "UserAssigned"
    identity_ids = [data.azurerm_user_assigned_identity.app.id]
  }

  dynamic "registry" {
    for_each = local.use_acr ? [local.acr_server] : []
    content {
      server   = registry.value
      identity = data.azurerm_user_assigned_identity.app.id
    }
  }

  # Public ingress is deliberate (D-003): the built-in auth below answers 401 to a request
  # without a valid token.
  ingress {
    external_enabled           = true
    target_port                = 8000
    transport                  = "auto"
    allow_insecure_connections = false

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 0
    max_replicas = 1

    container {
      name   = "api"
      image  = "${local.image_source}@${var.image_digest}"
      cpu    = 0.5
      memory = "1Gi"

      # Exactly the seven runtime settings of plan.md. None is a secret (A-029).
      env {
        name  = "ENV"
        value = "azure"
      }
      env {
        name  = "PROVIDER"
        value = "azure"
      }
      env {
        name  = "AZURE_OPENAI_ENDPOINT"
        value = "https://${data.azurerm_cognitive_account.openai.name}.openai.azure.com/openai/v1/"
      }
      env {
        name  = "AZURE_OPENAI_CHAT_DEPLOYMENT"
        value = "chat"
      }
      env {
        name  = "AZURE_OPENAI_EMBED_DEPLOYMENT"
        value = "embed"
      }
      env {
        name  = "AZURE_CLIENT_ID"
        value = data.azurerm_user_assigned_identity.app.client_id
      }
      env {
        name  = "APPLICATIONINSIGHTS_CONNECTION_STRING"
        value = data.azurerm_application_insights.this.connection_string
      }

      readiness_probe {
        transport = "HTTP"
        port      = 8000
        path      = "/healthz"
      }
    }
  }

  tags = local.tags
}

# Built-in authentication (R-05): Microsoft Entra ID, 401 for a request without a valid token,
# /healthz left open. Only tokens for this API (`api://<app client id>`) that were obtained by
# the deploy identity (the smoke check) or by the Azure CLI (a signed-in person) are accepted.
resource "azapi_resource" "auth" {
  type      = "Microsoft.App/containerApps/authConfigs@2026-07-01"
  name      = "current"
  parent_id = azurerm_container_app.api.id

  body = {
    properties = {
      platform = {
        enabled = true
      }
      globalValidation = {
        unauthenticatedClientAction = "Return401"
        excludedPaths               = ["/healthz"]
      }
      identityProviders = {
        azureActiveDirectory = {
          enabled = true
          registration = {
            clientId     = var.api_app_client_id
            openIdIssuer = "https://login.microsoftonline.com/${data.azurerm_client_config.current.tenant_id}/v2.0"
          }
          validation = {
            allowedAudiences = ["api://${var.api_app_client_id}"]
            defaultAuthorizationPolicy = {
              allowedApplications = [
                data.azurerm_user_assigned_identity.deploy.client_id,
                local.azure_cli_client_id,
              ]
            }
          }
        }
      }
    }
  }
}
