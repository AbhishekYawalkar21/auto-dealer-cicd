variable "aws_region" {
  type    = string
  default = "ap-southeast-2"
}

variable "project_name" {
  type    = string
  default = "autodealer"
}

variable "container_image" {
  description = "Full lowercase GHCR image URI, e.g., ghcr.io/username/auto-dealer-cicd:latest"
  type        = string
}

variable "alert_email" {
  description = "Email address for CloudWatch SNS alerts"
  type        = string
}