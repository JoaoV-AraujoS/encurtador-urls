variable "aws_region" {
  description = "Região permitida pelo Learner Lab."
  type        = string
  default     = "us-east-1"
}

variable "instance_type" {
  description = "Tipo de instância x86_64 da família T3 permitido pelo laboratório."
  type        = string
  default     = "t3.small"

  validation {
    condition     = can(regex("^t3[a]?\\.[a-z]+$", var.instance_type))
    error_message = "Use um tipo da família t3 ou t3a."
  }
}

variable "ami_id" {
  description = "AMI Amazon Linux 2023 x86_64 opcional para fixar a imagem."
  type        = string
  default     = null
}

variable "http_cidrs" {
  description = "Redes IPv4 autorizadas a acessar a interface e a API HTTP."
  type        = set(string)

  validation {
    condition = length(var.http_cidrs) > 0 && alltrue([
      for cidr in var.http_cidrs : can(cidrnetmask(cidr)) && try(tonumber(split("/", cidr)[1]) > 0, false)
    ])
    error_message = "Informe pelo menos um CIDR IPv4 restrito, como 203.0.113.10/32."
  }
}

variable "ssh_key_name" {
  description = "Nome de um par de chaves EC2 existente na região."
  type        = string
  default     = null
}

variable "ssh_cidr" {
  description = "CIDR IPv4 de administração. Omita para manter SSH fechado."
  type        = string
  default     = null

  validation {
    condition     = var.ssh_cidr == null || try(can(cidrnetmask(var.ssh_cidr)) && tonumber(split("/", var.ssh_cidr)[1]) > 0, false)
    error_message = "Use um CIDR IPv4 restrito para SSH."
  }
}

variable "instance_profile" {
  description = "Perfil IAM existente que permite à EC2 baixar o artefato no S3."
  type        = string
  default     = "LabInstanceProfile"
}
