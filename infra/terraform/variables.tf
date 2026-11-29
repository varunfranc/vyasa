variable "env" {
  description = "staging | prod"
  type        = string
}

variable "region" {
  description = "Mumbai: lowest latency to users and keeps personal data in India (DPDP Act)."
  type        = string
  default     = "ap-south-1"
}

variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "domain_name" {
  description = "API hostname, e.g. api.vyasji.in. Point DNS at the ALB output."
  type        = string
}

variable "acm_certificate_arn" {
  description = "ACM certificate (ap-south-1) covering domain_name."
  type        = string
}

variable "image_tag" {
  description = "Image tag deployed to all three services (set by CI to the git SHA)."
  type        = string
  default     = "latest"
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.small"
}

variable "db_multi_az" {
  type    = bool
  default = false
}

variable "api_desired" {
  type    = number
  default = 2
}

variable "worker_desired" {
  type    = number
  default = 1
}

variable "agent_desired" {
  description = "Each agent task handles several concurrent calls; scale with morning peak."
  type        = number
  default     = 2
}

variable "agent_max" {
  type    = number
  default = 10
}

variable "single_nat_gateway" {
  description = "One NAT for cost in staging; one per AZ in prod."
  type        = bool
  default     = true
}
