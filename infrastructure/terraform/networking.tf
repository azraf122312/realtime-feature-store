# Networking inputs + security groups for the feature-store services.
# VPC/subnets are assumed pre-existing (passed in) to keep this composable.

variable "vpc_id" {
  type        = string
  description = "Existing VPC id"
  default     = ""
}

variable "private_subnet_ids" {
  type        = string
  description = "Private subnet ids for MSK/Redis/RDS"
  default     = ""
}

resource "aws_security_group" "msk" {
  name_prefix = "${local.name}-msk-"
  vpc_id      = var.vpc_id
  tags        = local.tags
}

resource "aws_security_group" "redis" {
  name_prefix = "${local.name}-redis-"
  vpc_id      = var.vpc_id
  tags        = local.tags
}

resource "aws_security_group" "rds" {
  name_prefix = "${local.name}-rds-"
  vpc_id      = var.vpc_id
  tags        = local.tags
}

resource "aws_elasticache_subnet_group" "this" {
  name       = "${local.name}-cache"
  subnet_ids = split(",", var.private_subnet_ids)
}

resource "aws_db_subnet_group" "this" {
  name       = "${local.name}-db"
  subnet_ids = split(",", var.private_subnet_ids)
  tags       = local.tags
}
