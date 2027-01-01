variable "practice" {
  description = "true: the free practice cloud on this computer. false: real AWS, which can cost money."
  type        = bool
  default     = true
}

variable "practice_address" {
  description = "Where the practice cloud listens."
  type        = string
  default     = "http://localhost:4566"
}

variable "environment" {
  description = "Part of every name, so that a test and the real system can exist side by side."
  type        = string
  default     = "practice"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,20}$", var.environment))
    error_message = "Small letters, digits and hyphens only, for example: practice, test, live."
  }
}

variable "region" {
  description = "In which part of the world. Frankfurt keeps the data in the EU."
  type        = string
  default     = "eu-central-1"
}

variable "bucket_suffix" {
  description = "Bucket names must be unique in the whole world. For real AWS, add something like -4711."
  type        = string
  default     = ""
}

variable "alarm_email" {
  description = "Who gets the alarm. Empty: nobody."
  type        = string
  default     = ""
}
