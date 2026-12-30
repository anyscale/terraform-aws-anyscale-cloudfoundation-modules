# ---------------------------------------------------------------------------------------------------------------------
# Register the resources from main.tf as an Anyscale Cloud
# ---------------------------------------------------------------------------------------------------------------------

# The organization that the Anyscale API token belongs to.
data "anyscale_organization" "current" {}

# Anyscale needs the zone of each existing subnet.
data "aws_subnet" "existing" {
  for_each = toset(var.existing_subnet_ids)
  id       = each.value

  lifecycle {
    postcondition {
      condition     = self.vpc_id == var.existing_vpc_id
      error_message = "Every subnet in existing_subnet_ids must belong to existing_vpc_id."
    }
  }
}

resource "anyscale_cloud" "this" {
  name           = var.anyscale_cloud_name
  cloud_provider = "AWS"
  compute_stack  = "VM"
  region         = var.aws_region

  aws_config {
    vpc_id                    = var.existing_vpc_id
    subnet_ids_to_az          = { for id, subnet in data.aws_subnet.existing : id => subnet.availability_zone }
    security_group_ids        = [module.aws_anyscale_v2_existing_vpc.anyscale_security_group_id]
    controlplane_iam_role_arn = module.aws_anyscale_v2_existing_vpc.anyscale_iam_role_arn
    dataplane_iam_role_arn    = module.aws_anyscale_v2_existing_vpc.anyscale_iam_role_cluster_node_arn
    external_id               = module.aws_anyscale_v2_existing_vpc.anyscale_iam_role_external_id
  }

  object_storage {
    bucket_name = module.aws_anyscale_v2_existing_vpc.anyscale_s3_bucket_id
  }

  file_storage {
    file_storage_id = module.aws_anyscale_v2_existing_vpc.anyscale_efs_id
  }

  # On destroy, Anyscale uses the control plane role to remove load balancers, so the
  # role and its policies must outlive the cloud.
  depends_on = [module.aws_anyscale_v2_existing_vpc]

  lifecycle {
    # A cloud ID that names a different cloud would tag these resources with that cloud's
    # ID and narrow the control plane role to its instances, so stop the plan instead.
    precondition {
      condition = (
        var.anyscale_cloud_id == null ? true : length([
          for cloud in data.anyscale_clouds.existing.clouds : cloud.id
          if cloud.id == var.anyscale_cloud_id && cloud.name == var.anyscale_cloud_name
        ]) == 1
      )
      error_message = "No cloud visible to this token has this anyscale_cloud_id and anyscale_cloud_name. Check both values, and check which organization the Anyscale token belongs to."
    }
  }
}

# If you set anyscale_cloud_id to a cloud that already exists, for example one registered
# with the Anyscale CLI, Terraform imports it instead of creating one. This does nothing
# once the cloud is in the Terraform state.
import {
  for_each = toset(var.anyscale_cloud_id == null ? [] : [var.anyscale_cloud_id])
  to       = anyscale_cloud.this
  id       = each.value
}

# Without anyscale_cloud_id, an apply takes over a cloud that has the same name, or
# registers a second cloud if the name is different. The plan shows both as a create, so
# this check warns about them.
data "anyscale_clouds" "existing" {}

check "cloud_not_already_registered" {
  assert {
    condition = var.anyscale_cloud_id != null || length([
      for cloud in data.anyscale_clouds.existing.clouds : cloud.id
      if cloud.name == var.anyscale_cloud_name || cloud.external_id == module.aws_anyscale_v2_existing_vpc.anyscale_iam_role_external_id
    ]) == 0
    error_message = "An Anyscale Cloud with this name or external ID already exists. Stop and check which AWS resources it uses. If this configuration created it, set anyscale_cloud_id to the anyscale_cloud_id output. If you registered these same resources with the Anyscale CLI, follow the import steps in the README. For a separate cloud, choose a different name and external ID."
  }
}
