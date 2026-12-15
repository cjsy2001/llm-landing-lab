output "app_fqdn" {
  description = "Public host name of the container app."
  value       = azurerm_container_app.api.ingress[0].fqdn
}

output "image" {
  description = "The image reference that is deployed, by digest."
  value       = azurerm_container_app.api.template[0].container[0].image
}
