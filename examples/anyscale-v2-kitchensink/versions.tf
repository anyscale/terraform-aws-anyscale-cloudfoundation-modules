terraform {
  required_version = ">= 1.9"
  required_providers {
    # A minimum only, so this example follows the latest release. The provider can still
    # make breaking changes, so pin a version in your own configuration.
    anyscale = {
      source  = "anyscale/anyscale"
      version = ">= 0.52.0"
    }
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# Reads the API token from ANYSCALE_CLI_TOKEN, or from the file that
# `anyscale login` writes. Don't put a token in this file.
provider "anyscale" {}
