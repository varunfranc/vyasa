terraform {
  required_version = ">= 1.9"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # State lives in S3 with native locking. Create the bucket once by hand, then:
  #   terraform init -backend-config="bucket=<state-bucket>" -backend-config="key=vyasa/<env>.tfstate"
  backend "s3" {
    region       = "ap-south-1"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      Project     = "vyasa"
      Environment = var.env
      ManagedBy   = "terraform"
    }
  }
}
