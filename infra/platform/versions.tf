terraform {
  required_version = ">= 1.6"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.13"
    }
  }

  # State lives in the storage account that scripts/bootstrap.sh creates (Entra auth only, no
  # account key). Its name carries the suffix, so it is given at init time:
  #   terraform init -backend-config=storage_account_name=stllmlabtf<sfx>
  # In CI the OIDC login comes from the environment (ARM_USE_OIDC=true), so the same
  # configuration also works with the owner's `az login`.
  backend "azurerm" {
    resource_group_name = "rg-stf-llm-landing-lab"
    container_name      = "tfstate"
    key                 = "platform.tfstate"
    use_azuread_auth    = true
  }
}

# The subscription comes from ARM_SUBSCRIPTION_ID. It is never written here (D-002).
provider "azurerm" {
  # The deploy identity is Contributor on the resource group only and cannot register resource
  # providers; scripts/bootstrap.sh registers them once.
  resource_provider_registrations = "none"

  # A-023: Azure adds a "Failure Anomalies" alert rule to every Application Insights component,
  # without tags. `application_insights { disable_generated_rule = true }` is not used: the rule
  # is linked to an action group outside this resource group, and the deploy identity gets 403
  # LinkedAuthorizationFailed when the provider writes to it. scripts/tag_generated.sh tags the
  # rule after each apply instead.
  features {}
}
