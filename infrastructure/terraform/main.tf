# Cloud topology for the feature store (AWS). Local dev uses docker-compose;
# this provisions the production-grade managed equivalents.
#
#   terraform init && terraform plan -var environment=staging
#
# Modules are kept inline for readability; split into modules/ for real use.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "environment" {
  type        = string
  description = "staging | production"
}

locals {
  name = "feature-store-${var.environment}"
  tags = {
    Project     = "feature-store"
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

# --- Kafka (MSK) ------------------------------------------------------------
resource "aws_msk_cluster" "transactions" {
  cluster_name           = local.name
  kafka_version          = "3.6.0"
  number_of_broker_nodes = var.environment == "production" ? 3 : 2

  broker_node_group_info {
    instance_type   = var.environment == "production" ? "kafka.m5.large" : "kafka.t3.small"
    client_subnets  = var.private_subnet_ids
    security_groups = [aws_security_group.msk.id]
    storage_info {
      ebs_storage_info { volume_size = 100 }
    }
  }

  encryption_info {
    encryption_in_transit { client_broker = "TLS" }
  }

  tags = local.tags
}

# --- Online store (ElastiCache Redis) ---------------------------------------
resource "aws_elasticache_replication_group" "online_store" {
  replication_group_id = "${local.name}-redis"
  description          = "Feast online store"
  engine               = "redis"
  engine_version       = "7.1"
  node_type            = var.environment == "production" ? "cache.r6g.large" : "cache.t3.micro"
  num_cache_clusters   = var.environment == "production" ? 2 : 1
  automatic_failover_enabled = var.environment == "production"
  subnet_group_name    = aws_elasticache_subnet_group.this.name
  security_group_ids   = [aws_security_group.redis.id]
  # TTL eviction matches the feature TTL + buffer contract (ADR-001).
  parameter_group_name = aws_elasticache_parameter_group.volatile_ttl.name
  tags                 = local.tags
}

resource "aws_elasticache_parameter_group" "volatile_ttl" {
  name   = "${local.name}-volatile-ttl"
  family = "redis7"
  parameter {
    name  = "maxmemory-policy"
    value = "volatile-ttl"
  }
}

# --- Registry (RDS PostgreSQL) ----------------------------------------------
resource "aws_db_instance" "registry" {
  identifier            = "${local.name}-registry"
  engine                = "postgres"
  engine_version        = "16.3"
  instance_class        = var.environment == "production" ? "db.r6g.large" : "db.t3.micro"
  allocated_storage     = 50
  db_name               = "feast_registry"
  username              = "feast"
  manage_master_user_password = true # -> Secrets Manager, never hardcoded
  multi_az              = var.environment == "production"
  vpc_security_group_ids = [aws_security_group.rds.id]
  db_subnet_group_name  = aws_db_subnet_group.this.name
  skip_final_snapshot   = var.environment != "production"
  tags                  = local.tags
}

output "msk_bootstrap_brokers" {
  value = aws_msk_cluster.transactions.bootstrap_brokers_tls
}

output "redis_endpoint" {
  value = aws_elasticache_replication_group.online_store.primary_endpoint_address
}

output "registry_endpoint" {
  value = aws_db_instance.registry.endpoint
}
