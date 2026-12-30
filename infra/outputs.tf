output "registry" {
  value = azurerm_container_registry.main.name
}

output "page" {
  value = var.image_tag == "" ? "Build an image first, then set image_tag" : "https://${local.hostname}"
}
