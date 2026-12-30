variable "subscription_id" {
  description = "Azure subscription to use"
  type        = string
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "switzerlandnorth"
}

variable "registry_name" {
  description = "Name of the container registry. Must be unique in all of Azure, 5 to 50 letters and digits"
  type        = string
}

variable "image_tag" {
  description = "Version of the image to run. Leave empty on the first run, before an image exists"
  type        = string
  default     = ""
}

variable "allowed_ip_ranges" {
  description = "Networks that may open the page, for example [\"203.0.113.7/32\"]"
  type        = list(string)

  validation {
    condition     = length(var.allowed_ip_ranges) > 0 && !contains(var.allowed_ip_ranges, "0.0.0.0/0")
    error_message = "Name at least one network, and not the whole internet."
  }
}

variable "people" {
  description = "Who may sign in. Create entries with: python -m app.main key"
  type        = string
  sensitive   = true
}

variable "llm_url" {
  description = "Address of an OpenAI-style chat API. Empty means the fixed plan"
  type        = string
  default     = ""
}

variable "llm_model" {
  description = "Name of the AI model or deployment"
  type        = string
  default     = ""
}

variable "llm_key" {
  description = "Key for the AI model"
  type        = string
  default     = ""
  sensitive   = true
}
