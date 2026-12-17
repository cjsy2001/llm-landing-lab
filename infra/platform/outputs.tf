# The full v1 base URL, built from the account name so that it is known at plan time. It is
# what AZURE_OPENAI_ENDPOINT holds: not a bare hostname and not the account's `endpoint`
# attribute (plan.md "Runtime settings").
output "openai_endpoint" {
  description = "Base URL of the Azure OpenAI v1 API. Not a secret."
  value       = "https://${local.account_name}.openai.azure.com/openai/v1/"
}

output "openai_account_name" {
  description = "Name of the Azure OpenAI account."
  value       = azurerm_cognitive_account.openai.name
}
