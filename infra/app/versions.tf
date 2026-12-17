terraform {
  required_version = ">= 1.6"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.13"
    }
    # For the container app's auth config, which azurerm does not model (A-015).
    azapi = {
      source  = "Azure/azapi"
      version = "~> 2.14"
    }
  }

  # See infra/platform/versions.tf for how the storage account name and the login are given.
  backend "azurerm" {
    resource_group_name = "rg-stf-llm-landing-lab"
    container_name      = "tfstate"
    key                 = "app.tfstate"
    use_azuread_auth    = true
  }
}

# The subscription comes from ARM_SUBSCRIPTION_ID. It is never written here (D-002).
provider "azurerm" {
  resource_provider_registrations = "none"

  features {}
}

provider "azapi" {}
