# One small container on Azure. Only the addresses in allowed_ip_ranges can reach it, and every person signs in with a key.

terraform {
  required_version = ">= 1.6"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

locals {
  name     = "integration-support-agent"
  hostname = "${local.name}.${azurerm_container_app_environment.main.default_domain}"
}

resource "azurerm_resource_group" "main" {
  name     = "rg-${local.name}"
  location = var.location
}

# Every step and every decision arrives here as one JSON line.
resource "azurerm_log_analytics_workspace" "main" {
  name                = "log-${local.name}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
}

resource "azurerm_container_registry" "main" {
  name                = var.registry_name
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "Basic"
  admin_enabled       = false
}

# The app fetches its image with this identity, so no registry password exists.
resource "azurerm_user_assigned_identity" "app" {
  name                = "id-${local.name}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
}

resource "azurerm_role_assignment" "pull" {
  scope                = azurerm_container_registry.main.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}

resource "azurerm_container_app_environment" "main" {
  name                       = "env-${local.name}"
  location                   = azurerm_resource_group.main.location
  resource_group_name        = azurerm_resource_group.main.name
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id
}

resource "azurerm_container_app" "main" {
  count                        = var.image_tag == "" ? 0 : 1 # the first run creates the registry, the second one the app
  name                         = local.name
  resource_group_name          = azurerm_resource_group.main.name
  container_app_environment_id = azurerm_container_app_environment.main.id
  revision_mode                = "Single"
  depends_on                   = [azurerm_role_assignment.pull]

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.app.id]
  }

  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.app.id
  }

  secret {
    name  = "people"
    value = var.people
  }

  dynamic "secret" {
    for_each = nonsensitive(var.llm_key != "") ? [1] : []
    content {
      name  = "llm-key"
      value = var.llm_key
    }
  }

  ingress {
    external_enabled = true
    target_port      = 8100

    dynamic "ip_security_restriction" {
      for_each = var.allowed_ip_ranges
      content {
        name             = "allowed-${ip_security_restriction.key}"
        action           = "Allow"
        ip_address_range = ip_security_restriction.value
      }
    }

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    # The database is one file inside the container, so there must never be two copies.
    min_replicas = 1
    max_replicas = 1

    container {
      name   = "agent"
      image  = "${azurerm_container_registry.main.login_server}/${local.name}:${var.image_tag}"
      cpu    = 0.5
      memory = "1Gi"

      dynamic "env" {
        for_each = {
          for name, value in { ALLOWED_HOSTS = local.hostname, LLM_URL = var.llm_url, LLM_MODEL = var.llm_model } : name => value if value != ""
        }
        content {
          name  = env.key
          value = env.value
        }
      }
      env {
        name        = "PEOPLE"
        secret_name = "people"
      }
      dynamic "env" {
        for_each = nonsensitive(var.llm_key != "") ? [1] : []
        content {
          name        = "LLM_KEY"
          secret_name = "llm-key"
        }
      }

      liveness_probe {
        transport     = "HTTP"
        port          = 8100
        path          = "/health"
        initial_delay = 20
        header {
          name  = "Host"
          value = local.hostname
        }
      }
    }
  }
}
