# Throwaway hosts for a live test. Apply, test, destroy: see docs/testing.md.
terraform {
  required_version = ">= 1.9"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "account_id" {
  description = "The only account in which this may run"
  type        = string
}

variable "client_cidr" {
  description = "Your public address, as x.x.x.x/32"
  type        = string
  validation {
    condition     = endswith(var.client_cidr, "/32")
    error_message = "Only a single address may connect."
  }
}

variable "public_key" {
  description = "SSH public key made for this test"
  type        = string
}

variable "gpu_type" {
  description = "GPU instance type, or empty for none"
  type        = string
  default     = ""
  validation {
    condition     = contains(["", "g4dn.xlarge", "g6f.large"], var.gpu_type)
    error_message = "Only the cheapest GPU types are allowed."
  }
}

variable "max_minutes" {
  description = "Hosts shut down and terminate after this time"
  type        = number
  default     = 240
}

provider "aws" {
  region              = "eu-west-2"
  allowed_account_ids = [var.account_id]
  default_tags {
    tags = {
      Project     = "SRE-Agent-Forge"
      Owner       = "Kubegrind"
      Purpose     = "Live-Testing"
      Temporary   = "true"
      AutoCleanup = "true"
    }
  }
}

locals {
  hosts = merge(
    {
      control = { type = "t3.large", ami = data.aws_ssm_parameter.ubuntu.value, disk = 40 }
      ubuntu  = { type = "t3.small", ami = data.aws_ssm_parameter.ubuntu.value, disk = 10 }
      al2023  = { type = "t3.micro", ami = data.aws_ssm_parameter.al2023.value, disk = 10 }
    },
    var.gpu_type == "" ? {} : {
      gpu = { type = var.gpu_type, ami = data.aws_ssm_parameter.ubuntu.value, disk = 80 }
    },
  )
}

data "aws_ssm_parameter" "ubuntu" {
  name = "/aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id"
}

data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

resource "aws_vpc" "test" {
  cidr_block           = "10.99.0.0/24"
  enable_dns_hostnames = true
  tags                 = { Name = "sre-live" }
}

resource "aws_internet_gateway" "test" {
  vpc_id = aws_vpc.test.id
}

resource "aws_subnet" "test" {
  vpc_id                  = aws_vpc.test.id
  cidr_block              = "10.99.0.0/25"
  availability_zone       = "eu-west-2a"
  map_public_ip_on_launch = true
}

resource "aws_route_table" "test" {
  vpc_id = aws_vpc.test.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.test.id
  }
}

resource "aws_route_table_association" "test" {
  subnet_id      = aws_subnet.test.id
  route_table_id = aws_route_table.test.id
}

resource "aws_security_group" "test" {
  name        = "sre-live"
  description = "SSH from one address and between the test hosts"
  vpc_id      = aws_vpc.test.id
  ingress {
    description = "SSH from the tester"
    protocol    = "tcp"
    from_port   = 22
    to_port     = 22
    cidr_blocks = [var.client_cidr]
  }
  ingress {
    description = "SSH between the test hosts"
    protocol    = "tcp"
    from_port   = 22
    to_port     = 22
    self        = true
  }
  egress {
    protocol    = "-1"
    from_port   = 0
    to_port     = 0
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_key_pair" "test" {
  key_name   = "sre-live"
  public_key = var.public_key
}

resource "aws_instance" "host" {
  for_each                             = local.hosts
  ami                                  = each.value.ami
  instance_type                        = each.value.type
  subnet_id                            = aws_subnet.test.id
  vpc_security_group_ids               = [aws_security_group.test.id]
  key_name                             = aws_key_pair.test.key_name
  instance_initiated_shutdown_behavior = "terminate"
  # If the cleanup is forgotten, the host still goes away.
  user_data = "#!/bin/sh\nshutdown -h +${var.max_minutes}\n"

  # No instance profile: the hosts have no AWS permissions.
  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  root_block_device {
    volume_type           = "gp3"
    volume_size           = each.value.disk
    encrypted             = true
    delete_on_termination = true
  }
  dynamic "credit_specification" {
    for_each = startswith(each.value.type, "t3.") ? [1] : []
    content {
      cpu_credits = "standard"
    }
  }
  tags = { Name = "sre-live-${each.key}" }
  volume_tags = {
    Name        = "sre-live-${each.key}"
    Project     = "SRE-Agent-Forge"
    Owner       = "Kubegrind"
    Purpose     = "Live-Testing"
    Temporary   = "true"
    AutoCleanup = "true"
  }
}

output "hosts" {
  value = { for name, host in aws_instance.host : name => { public = host.public_ip, private = host.private_ip } }
}
