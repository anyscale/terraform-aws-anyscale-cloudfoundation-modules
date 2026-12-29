data "aws_availability_zones" "default" {
  #checkov:skip=CKV_AWS_394:A new zone can't add subnets, because the CIDR lists set the count. It can move them if its name sorts before a zone in use. Set availability_zones to prevent that.
  count = var.module_enabled ? 1 : 0

  filter {
    name   = "opt-in-status"
    values = ["opt-in-not-required"]
  }
}
