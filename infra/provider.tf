# How Terraform reaches the cloud.

terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = var.region

  # The practice cloud accepts any key. For real AWS these stay empty, and Terraform uses the sign-in
  # of the person who runs it. A real key must never stand here.
  access_key                  = var.practice ? "test" : null
  secret_key                  = var.practice ? "test" : null
  skip_credentials_validation = var.practice
  skip_metadata_api_check     = var.practice
  skip_requesting_account_id  = var.practice
  s3_use_path_style           = var.practice

  # Practice: every service is at the same address on this computer.
  dynamic "endpoints" {
    for_each = var.practice ? [var.practice_address] : []
    content {
      cloudwatch     = endpoints.value
      iam            = endpoints.value
      s3             = endpoints.value
      secretsmanager = endpoints.value
      sns            = endpoints.value
      sqs            = endpoints.value
      sts            = endpoints.value
    }
  }

  # Labels on everything, to see in the bill what belongs to what. The practice cloud has no bill.
  default_tags {
    tags = var.practice ? {} : {
      Project     = "documind"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}
