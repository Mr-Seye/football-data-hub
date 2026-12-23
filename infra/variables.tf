variable "aws_account_id" {
  description = "AWS account that will own the analytics resources."
  type        = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "Enter a 12-digit AWS account ID."
  }
}

variable "aws_region" {
  description = "AWS region for storage, catalog and queries."
  type        = string
  default     = "eu-west-2"
}

variable "project_name" {
  description = "Lowercase resource prefix, unique within the account and region."
  type        = string
  default     = "football-data-hub"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.project_name))
    error_message = "Use 3–20 lowercase letters, digits or hyphens, starting with a letter."
  }
}

variable "snapshot_dir" {
  description = "Local directory returned by etl.py, containing manifest.json and both Parquet files."
  type        = string
}

variable "query_scan_limit_bytes" {
  description = "Athena per-query bytes-scanned cutoff."
  type        = number
  default     = 104857600
  validation {
    condition     = var.query_scan_limit_bytes >= 10485760 && floor(var.query_scan_limit_bytes) == var.query_scan_limit_bytes
    error_message = "Set an integer limit of at least 10 MiB."
  }
}
