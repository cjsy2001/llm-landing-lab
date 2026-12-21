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

variable "chat_capacity" {
  description = "Capacity of the `chat` deployment, in thousands of tokens per minute."
  type        = number
  default     = 30
}

variable "embed_capacity" {
  description = "Capacity of the `embed` deployment, in thousands of tokens per minute."
  type        = number
  default     = 100
}

variable "eval_principal_object_id" {
  description = "Optional Entra object id of the person who runs the Azure eval locally (D-012). Empty: no assignment."
  type        = string
  default     = ""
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
