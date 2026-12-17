variable "resource_group_name" {
  description = "The spec's resource group, created by scripts/bootstrap.sh."
  type        = string
  default     = "rg-stf-llm-landing-lab"
}

variable "owner" {
  description = "Value of the `owner` tag: the repo owner's GitHub handle."
  type        = string
  default     = "cjsy2001"
}

variable "product_line" {
  description = "Value of the `product_line` tag, required by the subscription's tag policy."
  type        = string
  default     = "central"
}

variable "environment" {
  description = "Value of the `environment` tag, required by the subscription's tag policy."
  type        = string
  default     = "development"
}

variable "image_repository" {
  description = "Image repository on GHCR, without a tag or digest."
  type        = string
  default     = "ghcr.io/cjsy2001/llm-landing-lab"
}

variable "image_digest" {
  description = "Digest of the image to deploy, as pushed and scanned by the deploy workflow."
  type        = string

  validation {
    condition     = can(regex("^sha256:[0-9a-f]{64}$", var.image_digest))
    error_message = "image_digest must be sha256:<64 hex characters>; the app is deployed by digest only."
  }
}

variable "api_app_client_id" {
  description = "Client id of the `llmlab-api` app registration (GitHub secret API_APP_CLIENT_ID). Never committed."
  type        = string

  validation {
    condition     = can(regex("^[0-9a-fA-F-]{36}$", var.api_app_client_id))
    error_message = "api_app_client_id must be a GUID."
  }
}

variable "fallbacks" {
  description = "Values of infra/fallbacks.txt (plan.md \"Fallback switch\")."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for value in var.fallbacks : contains(["a014", "a018"], value)])
    error_message = "Known fallback values are a014 and a018."
  }
}
