<!-- The Terraform Registry puts every image on its own line unless it has this inline style. -->
<p>
  <a href="https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/actions"><img style="display:inline" alt="Build Status" src="https://img.shields.io/github/actions/workflow/status/anyscale/terraform-aws-anyscale-cloudfoundation-modules/main.yml?style=for-the-badge"></a>
  <a href="https://github.com/hashicorp/terraform/releases"><img style="display:inline" alt="Terraform Version" src="https://img.shields.io/badge/terraform-1.9.x+%20-623CE4.svg?logo=terraform&amp;style=for-the-badge&amp;labelColor=DDDDDD"></a>
  <a href="https://github.com/opentofu/opentofu/releases"><img style="display:inline" alt="OpenTofu Version" src="https://img.shields.io/badge/opentofu-1.9.0+%20-623CE4.svg?logo=opentofu&amp;logoColor=black&amp;style=for-the-badge&amp;labelColor=DDDDDD"></a>
  <a href="https://github.com/terraform-providers/terraform-provider-aws/releases"><img style="display:inline" alt="AWS Provider Version" src="https://img.shields.io/badge/AWS-6.37+-F8991D.svg?logo=terraform&amp;style=for-the-badge&amp;labelColor=DDDDDD"></a>
  <a href="https://docs.anyscale.com/reference/quickstart-cli"><img style="display:inline" alt="Anyscale CLI" src="https://img.shields.io/badge/anyscale%20cli-0.26.125+-0066FF.svg?style=for-the-badge&amp;labelColor=CCE0FF&amp;logo=data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAzIiBoZWlnaHQ9IjIwMyIgdmlld0JveD0iMCAwIDIwMyAyMDMiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xNDMuNzg5IDEwNC42NzVMMTE2LjMyMyAxNTIuMjUySDE3MS42MzVDMTczLjY2NiAxNTIuMjUyIDE3NS41NDUgMTUxLjE3IDE3Ni41NyAxNDkuNDA1TDIwMi4zOTUgMTA0LjY3NUgxNDMuNzg5WiIgZmlsbD0iIzAwNjZGRiIvPgo8cGF0aCBkPSJNMjAyLjM5NSA5OC4zMjUzTDE3Ni41NyA1My41OTQ5QzE3NS41NTUgNTEuODI5NiAxNzMuNjc2IDUwLjc0NzYgMTcxLjYzNSA1MC43NDc2SDExNi4zMjNMMTQzLjc4OSA5OC4zMjUzSDIwMi4zOTVaIiBmaWxsPSIjMDA2NkZGIi8+CjxwYXRoIGQ9Ik02MS4zODk0IDUwLjc0NzZIMTE2LjMyMkw4OC42NjYxIDIuODQ3MjZDODcuNjUwNiAxLjA4MTk2IDg1Ljc3MTQgMCA4My43MzA5IDBIMzIuMDgxNkw2MS4zNzk5IDUwLjc0NzZINjEuMzg5NFoiIGZpbGw9IiMwMDY2RkYiLz4KPHBhdGggZD0iTTI2LjU4NjQgMy4xNjk5NUwwLjc2MTc2NCA0Ny45MDA0Qy0wLjI1Mzc1OCA0OS42NjU3IC0wLjI1Mzc1OCA1MS44Mjk2IDAuNzYxNzY0IDUzLjU5NDlMMjguNDE4MSAxMDEuNDk1TDU1Ljg4NDcgNTMuOTE3NkwyNi41ODY0IDMuMTY5OTVaIiBmaWxsPSIjMDA2NkZGIi8+CjxwYXRoIGQ9Ik01NS44OTQyIDE0OS4wNzNMMjguNDI3NiAxMDEuNDk1TDAuNzYxNzY0IDE0OS40MDVDLTAuMjUzNzU4IDE1MS4xNyAtMC4yNTM3NTggMTUzLjMzNCAwLjc2MTc2NCAxNTUuMUwyNi41ODY0IDE5OS44M0w1NS44ODQ3IDE0OS4wODJMNTUuODk0MiAxNDkuMDczWiIgZmlsbD0iIzAwNjZGRiIvPgo8cGF0aCBkPSJNMzIuMDgxNiAyMDNIODMuNzMwOUM4NS43NjE5IDIwMyA4Ny42NDExIDIwMS45MTggODguNjY2MSAyMDAuMTUzTDExNi4zMjIgMTUyLjI1Mkg2MS4zODk0TDMyLjA5MTEgMjAzSDMyLjA4MTZaIiBmaWxsPSIjMDA2NkZGIi8+Cjwvc3ZnPg=="></a>
</p>

# Terraform Modules for Anyscale Cloud Foundations on AWS
[Terraform] modules to manage cloud infrastructure for Anyscale. This builds the foundational cloud resources needed to run Anyscale in a cloud environment. This module and sub-modules support AWS Cloud.

**THIS IS PROVIDED AS A STARTING POINT**

**USE AT YOUR OWN RISK**

## AWS Cloud Resources

For deploying Anyscale on AWS, the minimum required resources are detailed in the [Anyscale AWS Deployment Guide](https://docs.anyscale.com/administration/cloud-deployment/deploy-aws-cloud). This can be used to build the resources to support Customer Defined Networking Clouds (diagrammed below) as well as Direct Networking clouds.

<img src="https://docs.anyscale.com/assets/images/aws-customer-defined-8aa89173503e86a25a0f47d3b58363fb.png" alt="Customer Defined Networking" width="800"/>

To streamline long-term management and to enable customization, we've modularized the resources into the following Terraform sub-modules:

| Name | Optional/Required | Description |
|------|------------------|-------------|
| aws-anyscale-iam | Required | Builds IAM roles and policies for secure cross-account access from the Anyscale control plane and EC2 instances in the data plane. |
| aws-anyscale-securitygroups | Required | Configures security groups essential for Anyscale clusters and (optional) EFS storage. |
| aws-anyscale-s3 | Required | Creates an S3 bucket to store logs and shared resources. |
| aws-anyscale-s3-policy | Required | Implements an S3 bucket policy, integrating with the `aws-anyscale-iam` module for comprehensive access control. |
| aws-anyscale-vpc | Optional | Creates a basic (opinionated) VPC for Anyscale. |
| aws-anyscale-efs | Optional | Deploys EFS storage solutions supporting Anyscale Clusters. |
| aws-anyscale-memorydb | Optional | Sets up MemoryDB for Anyscale Services Redis Cache. |

### Customization

These modules are designed with best practices in mind, ensuring a secure, efficient, and scalable Anyscale deployment on AWS. Each module is standalone, allowing you the flexibility to disable any you don't need. This is handy if you're looking to incorporate custom solutions for specific resources.

If you choose to disable a module, the responsibility to create and manage that resource shifts to you. This flexibility is ideal if you have existing network setups (e.g., VPCs), or need tailored configurations for S3, IAM, EFS, or other services. The Anyscale Terraform Modules are particularly useful for integrating Anyscale components with pre-existing infrastructure, ensuring a smooth blend between what you already have and what you need.


### Examples
The [examples folder](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/tree/main/examples) has complete configurations to copy. All but one register the Anyscale Cloud with the [Anyscale Terraform provider](https://registry.terraform.io/providers/anyscale/anyscale/latest), so one `terraform apply` builds the AWS resources and creates the cloud. They need an Anyscale API token; the [getting started guide](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/blob/main/getting-started.md) lists the order in which the provider looks for one. Only `anyscale-v2` leaves registration to the Anyscale CLI.

If you registered these AWS resources with the CLI, follow the import instructions in your original example's README before applying a provider-based update. Without the cloud ID, an apply can take over a same-name cloud or register the same resources twice.

These include:
- [anyscale-v2-commonname](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/tree/main/examples/anyscale-v2-commonname) - Create a public-subnet cloud with a common AWS name prefix, without EFS or MemoryDB. The getting started guide uses this one.
- [anyscale-v2-existing-vpc](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/tree/main/examples/anyscale-v2-existing-vpc) - Pass in an existing VPC and Subnets - build everything else.
- [anyscale-v2-privatesubnets](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/tree/main/examples/anyscale-v2-privatesubnets) - Build everything - only provide Anyscale cluster access to private subnets that are behind a NAT GW.
- [anyscale-v2-existing-s3](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/tree/main/examples/anyscale-v2-existing-s3) - Use an existing S3 bucket. Build everything else.
- [anyscale-v2-kms](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/tree/main/examples/anyscale-v2-kms) - Use KMS for encryption.
- [anyscale-v2-kitchensink](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/tree/main/examples/anyscale-v2-kitchensink) - Use as many configuration options as possible to build the resources for an Anyscale Cloud.
- [anyscale-v2](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/tree/main/examples/anyscale-v2) - Build a stack with the fewest possible parameters. Use it only if you want to register the cloud with the Anyscale CLI.

Additional examples can be requested via an [issues] ticket.

### Specific Module Notes

#### External ID
Anyscale clouds can use a custom [external ID](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_common-scenarios_third-party.html). For a new cloud, replace the sample organization ID with yours and use a unique random suffix. The root module joins them with a hyphen. Anyscale Services needs the organization prefix for a custom external ID. If you call the IAM submodule directly, supply the full external ID.

ex:
```hcl
anyscale_org_id      = "org_1234567890abcdef"
anyscale_external_id = "1234567890abcdef"
```

Preserve the exact input for existing clouds, even if it already contains the organization ID. Changing the effective value replaces a provider-managed cloud and can break role access for a CLI-managed cloud.

#### IAM sub-module

##### Cloudwatch Logs Policy
By default, we do not create the IAM policies for enabling [Cloudwatch logging](https://docs.anyscale.com/monitoring/exporting-logs). This can be enabled by setting the variable `create_cluster_node_cloudwatch_policy` to `true`.

ex:
```hcl
create_cluster_node_cloudwatch_policy = true
```

#### MemoryDB sub-module
The `aws-anyscale-memorydb` sub-module is used to create a Redis cache that can be used with Anyscale Services to provide [head node fault tolerance](https://docs.anyscale.com/services/head-node-fault-tolerance). This module is disabled by default.

To enable this sub-module, pass the following in to the root module:

```hcl
create_memorydb_resources = true
```

## Usage

Terraform 1.9.0 or later, or OpenTofu 1.9.0 or later, is required.

The following is the bare-minimum configuration for the module. More detailed examples can be found above.

```hcl
module "aws_anyscale_v2" {
  source = "anyscale/anyscale-cloudfoundation-modules/aws"

  # External ID for the control plane role's trust policy - the module adds anyscale_org_id in front
  anyscale_org_id      = "org_1234567890abcdef"
  anyscale_external_id = "1234567890abcdef"

  # VPC Related
  anyscale_vpc_cidr_block     = "172.24.0.0/16"
  anyscale_vpc_public_subnets = ["172.24.101.0/24", "172.24.102.0/24", "172.24.103.0/24"]

  # Security Group - Ingress CIDR Range (Your Public/Private IP Addresses used to access Anyscale)
  security_group_ingress_allow_access_from_cidr_range = "10.100.0.0/22"
}
```

The module builds only the AWS resources. It doesn't register an Anyscale Cloud; do that next.

### Register the cloud with the Anyscale provider (recommended)

Add the [Anyscale Terraform provider](https://registry.terraform.io/providers/anyscale/anyscale/latest) to the same configuration, and one `terraform apply` builds the resources and registers the cloud:

```hcl
terraform {
  required_providers {
    anyscale = {
      source  = "anyscale/anyscale"
      version = ">= 0.52.0"
    }
  }
}

resource "anyscale_cloud" "this" {
  name           = "my-anyscale-cloud"
  cloud_provider = "AWS"
  compute_stack  = "VM"
  region         = "us-east-2" # the region your AWS provider uses

  aws_config {
    vpc_id                    = module.aws_anyscale_v2.anyscale_vpc_id
    subnet_ids_to_az          = module.aws_anyscale_v2.anyscale_vpc_public_subnet_ids_az_map
    security_group_ids        = [module.aws_anyscale_v2.anyscale_security_group_id]
    controlplane_iam_role_arn = module.aws_anyscale_v2.anyscale_iam_role_arn
    dataplane_iam_role_arn    = module.aws_anyscale_v2.anyscale_iam_role_cluster_node_arn
    external_id               = module.aws_anyscale_v2.anyscale_iam_role_external_id
  }

  object_storage {
    bucket_name = module.aws_anyscale_v2.anyscale_s3_bucket_id
  }

  # The module creates EFS by default. Remove this block if you set create_efs_resources = false.
  file_storage {
    file_storage_id = module.aws_anyscale_v2.anyscale_efs_id
  }

  # On destroy, Anyscale uses the control plane role to remove load balancers, so the
  # role and its policies must outlive the cloud.
  depends_on = [module.aws_anyscale_v2]
}

output "anyscale_cloud_id" {
  value = anyscale_cloud.this.id
}
```

Use an Anyscale token from the organization in `anyscale_org_id`, and a name that no other cloud in that organization uses.

**Before the first apply,** check that no cloud in your organization has this name or uses these AWS resources. If an unrelated cloud has the name, choose another. Without an import, applying with the same name can take over a cloud and change its settings. A different name can register the same resources as a second cloud. The plan shows a create in both cases.

If these AWS resources already belong to a cloud, keep your existing AWS configuration, module address, backend and workspace. If Terraform already manages the cloud, use its existing state. If you registered it with the CLI, match the cloud's name and settings in `anyscale_cloud.this` and set the module's `anyscale_cloud_id` to the existing ID. Add an `import` block with `to = anyscale_cloud.this` and `id` set to that same ID. Plan before applying. Expect one cloud import and no creates, replacements or deletions. Review any in-place changes.

For a new deployment without EFS, see [anyscale-v2-commonname](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/tree/main/examples/anyscale-v2-commonname). If you already use that example, follow its [import steps](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/blob/main/getting-started.md#if-you-already-registered-this-cloud-with-the-cli). It checks the cloud ID against the name.

To add resources to a cloud that `anyscale_cloud` registered, use the provider's [`anyscale_cloud_resource`](https://registry.terraform.io/providers/anyscale/anyscale/latest/docs/resources/cloud_resource). Anyscale runs services on the cloud's primary resource unless multi-resource services are enabled for the cloud.

### Set the cloud ID after registration

Do this whichever way you register the cloud. Set the module's `anyscale_cloud_id` to the new cloud's ID and apply again. This adds the cloud ID tag to the resources and tag conditions to selected control plane permissions, including EC2 instance management. Expect in-place updates, and stop if the plan proposes replacement or deletion.

With the provider, `terraform output -raw anyscale_cloud_id` prints the ID. Copy the value: a reference to `anyscale_cloud.this.id` in the module block is a dependency cycle.

### Registering with the Anyscale CLI instead

**Only if you don't use the Anyscale provider.** Skip this section if Terraform registers your cloud: running the command as well can register the same resources as a second cloud.

The [anyscale-v2](https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/tree/main/examples/anyscale-v2) example prints an `anyscale cloud register` command with your resource values. Replace `<CUSTOMER_DEFINED_NAME>` with a unique cloud name, and run it only for a new registration.

<details>
<summary>Example <code>anyscale cloud register</code> command</summary>

```bash
anyscale cloud register --provider aws \
  --name <CUSTOMER_DEFINED_NAME> \
  --region us-west-2 \
  --vpc-id vpc-abcdefghijklmnopq \
  --subnet-ids subnet-abcdefghijklmnop1,subnet-abcdefghijklmnop2,subnet-abcdefghijklmnop3 \
  --security-group-ids sg-abcdefghijklmnopq \
  --s3-bucket-id anyscale-tf-abcdefgh1234 \
  --anyscale-iam-role-id arn:aws:iam::123456789012:role/anyscale-tf-abcdefgh1234-crossacct-iam-role \
  --instance-iam-role-id arn:aws:iam::123456789012:role/anyscale-tf-abcdefgh1234-cluster-node-role \
  --efs-id fs-abcdefghijklmnopq \
  --external-id org_1234567890abcdef-1234567890abcdef
```

</details>

- **External ID:** for the module configuration above, `--external-id` takes the exact `anyscale_iam_role_external_id` module output, here `org_1234567890abcdef-1234567890abcdef`. The unmodified `anyscale-v2` example omits that flag.
- **Cloud ID:** if you use `anyscale-v2`, set its `anyscale_cloud_id` to the cloud ID the command returns before applying again, or the next apply removes the trust condition.

To add resources to a cloud you registered with the CLI, save the `anyscale_cloud_resource_yaml` output of `anyscale-v2` and pass it to `anyscale cloud resource create`:

```bash
terraform output -raw anyscale_cloud_resource_yaml > cloud-resource.yaml
anyscale cloud resource create --cloud <existing-cloud-name> --file cloud-resource.yaml
```

<details>
<summary>Example cloud resource YAML</summary>

```yaml
name: vm-aws-us-west-2
provider: AWS
compute_stack: VM
region: us-west-2
networking_mode: PUBLIC
object_storage:
  bucket_name: s3://anyscale-bucket-name
file_storage:
  file_storage_id: fs-12345678
aws_config:
  vpc_id: vpc-12345678
  subnet_ids:
    - subnet-12345678
    - subnet-87654321
  security_group_ids:
    - sg-12345678
  anyscale_iam_role_id: arn:aws:iam::123456789012:role/anyscale-role
  cluster_iam_role_id: arn:aws:iam::123456789012:role/cluster-role
```

</details>

## Reporting Issues

We use GitHub [Issues] to track community reported issues and missing features.

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.9 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 6.37.0, < 7.0 |
| <a name="requirement_random"></a> [random](#requirement\_random) | ~> 3.0 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_aws"></a> [aws](#provider\_aws) | >= 6.37.0, < 7.0 |
| <a name="provider_random"></a> [random](#provider\_random) | ~> 3.0 |

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_aws_anyscale_efs"></a> [aws\_anyscale\_efs](#module\_aws\_anyscale\_efs) | ./modules/aws-anyscale-efs | n/a |
| <a name="module_aws_anyscale_iam"></a> [aws\_anyscale\_iam](#module\_aws\_anyscale\_iam) | ./modules/aws-anyscale-iam | n/a |
| <a name="module_aws_anyscale_memorydb"></a> [aws\_anyscale\_memorydb](#module\_aws\_anyscale\_memorydb) | ./modules/aws-anyscale-memorydb | n/a |
| <a name="module_aws_anyscale_s3"></a> [aws\_anyscale\_s3](#module\_aws\_anyscale\_s3) | ./modules/aws-anyscale-s3 | n/a |
| <a name="module_aws_anyscale_s3_policy"></a> [aws\_anyscale\_s3\_policy](#module\_aws\_anyscale\_s3\_policy) | ./modules/aws-anyscale-s3-policy | n/a |
| <a name="module_aws_anyscale_securitygroup_self"></a> [aws\_anyscale\_securitygroup\_self](#module\_aws\_anyscale\_securitygroup\_self) | ./modules/aws-anyscale-securitygroups | n/a |
| <a name="module_aws_anyscale_vpc"></a> [aws\_anyscale\_vpc](#module\_aws\_anyscale\_vpc) | ./modules/aws-anyscale-vpc | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [random_id.common_name](https://registry.terraform.io/providers/hashicorp/random/latest/docs/resources/id) | resource |
| [aws_subnet.existing_subnets](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/subnet) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_anyscale_access_role_description"></a> [anyscale\_access\_role\_description](#input\_anyscale\_access\_role\_description) | (Optional) The IAM role description for the Anysclae IAM access role.<br/><br/>This role is used for cross account access from the Anyscale Controlplane to an AWS account and allows access to manage AWS resources.<br/><br/>ex:<pre>anyscale_access_role_description = "Anyscale cross account access role"</pre> | `string` | `"Anyscale access role"` | no |
| <a name="input_anyscale_access_role_trusted_role_arns"></a> [anyscale\_access\_role\_trusted\_role\_arns](#input\_anyscale\_access\_role\_trusted\_role\_arns) | (Optional) Access Role Trusted Role ARNs.<br/><br/>A list of ARNs of IAM roles that are allowed to assume the Anyscale IAM access role.<br/>Default is an empty list and the default in the `aws-anyscale-iam` sub-module is used.<br/>This variable should not be used unless directed by Anyscale. | `list(string)` | `[]` | no |
| <a name="input_anyscale_access_servicesv2_policy_description"></a> [anyscale\_access\_servicesv2\_policy\_description](#input\_anyscale\_access\_servicesv2\_policy\_description) | (Optional) Anyscale servicesv2 IAM policy description.<br/><br/>ex:<pre>anyscale_access_servicesv2_policy_description = "Anyscale Services v2 IAM Policy which is used by the Anyscale IAM Access Role"</pre> | `string` | `"Anyscale Services v2 IAM Policy which is used by the Anyscale IAM Access Role"` | no |
| <a name="input_anyscale_access_servicesv2_policy_name"></a> [anyscale\_access\_servicesv2\_policy\_name](#input\_anyscale\_access\_servicesv2\_policy\_name) | (Optional) Name for the Anyscale default servicesv2 IAM policy.<br/><br/>If left `null`, will default to `anyscale_access_servicesv2_policy_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_access_servicesv2_policy_prefix` variable.<br/><br/>ex:<pre>anyscale_access_servicesv2_policy_name = "anyscale-servicesv2-policy"</pre> | `string` | `null` | no |
| <a name="input_anyscale_access_servicesv2_policy_prefix"></a> [anyscale\_access\_servicesv2\_policy\_prefix](#input\_anyscale\_access\_servicesv2\_policy\_prefix) | (Optional) Name prefix for the Anyscale default servicesv2 IAM policy.<br/><br/>If `anyscale_access_servicesv2_policy_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-servicesv2-` in a local variable.<br/><br/>ex:<pre>anyscale_access_servicesv2_policy_prefix = "anyscale-servicesv2-policy-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_access_steadystate_policy_description"></a> [anyscale\_access\_steadystate\_policy\_description](#input\_anyscale\_access\_steadystate\_policy\_description) | (Optional) Anyscale steady state IAM policy description.<br/><br/>ex:<pre>anyscale_access_steadystate_policy_description = "Anyscale Steady State IAM Policy which is used by the Anyscale IAM Access Role"</pre> | `string` | `"Anyscale Steady State IAM Policy which is used by the Anyscale IAM Access Role"` | no |
| <a name="input_anyscale_access_steadystate_policy_name"></a> [anyscale\_access\_steadystate\_policy\_name](#input\_anyscale\_access\_steadystate\_policy\_name) | (Optional) Name for the Anyscale default steady state IAM policy.<br/><br/>If left `null`, will default to `anyscale_access_steadystate_policy_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_access_steadystate_policy_prefix` variable.<br/><br/>ex:<pre>anyscale_access_steadystate_policy_name = "anyscale-steadystate-policy"</pre> | `string` | `null` | no |
| <a name="input_anyscale_access_steadystate_policy_prefix"></a> [anyscale\_access\_steadystate\_policy\_prefix](#input\_anyscale\_access\_steadystate\_policy\_prefix) | (Optional) Name prefix for the Anyscale default steady state IAM policy.<br/><br/>If `anyscale_access_steadystate_policy_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-steady_state-` in a local variable.<br/><br/>ex:<pre>anyscale_access_steadystate_policy_prefix = "anyscale-steadystate-policy-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_accessrole_custom_policy"></a> [anyscale\_accessrole\_custom\_policy](#input\_anyscale\_accessrole\_custom\_policy) | (Optional) Anyscale custom IAM policy.<br/><br/>The module attaches this policy alongside the default Anyscale access role policies unless you set<br/>`create_anyscale_access_custom_policy` to `false`.<br/><br/>Note: Any customizations to the IAM Role need to be carefully tested and Anyscale is not<br/>responsible for any problems that may occur due to misconfiguring the policy and/or Anyscale Access Role.<br/><br/>Must be a valid IAM policy.<br/><br/>ex:<pre>anyscale_accessrole_custom_policy = {<br/>  "Version": "2012-10-17",<br/>  "Statement": [<br/>    {<br/>      "Sid": "AllowAllActions",<br/>      "Effect": "Allow",<br/>      "Action": "*",<br/>      "Resource": "*"<br/>    }<br/>  ]<br/>}</pre> | `string` | `null` | no |
| <a name="input_anyscale_accessrole_custom_policy_description"></a> [anyscale\_accessrole\_custom\_policy\_description](#input\_anyscale\_accessrole\_custom\_policy\_description) | (Optional) Anyscale IAM custom policy description.<br/><br/>ex:<pre>anyscale_accessrole_custom_policy_description = "Anyscale custom IAM policy"</pre> | `string` | `"Anyscale custom IAM policy"` | no |
| <a name="input_anyscale_accessrole_custom_policy_name"></a> [anyscale\_accessrole\_custom\_policy\_name](#input\_anyscale\_accessrole\_custom\_policy\_name) | (Optional) Name for an Anyscale custom IAM policy.<br/><br/>If left `null`, will default to `anyscale_custom_policy_name_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_accessrole_custom_policy_name_prefix` variable.<br/><br/>ex:<pre>anyscale_accessrole_custom_policy_name = "anyscale-custom-policy"</pre> | `string` | `null` | no |
| <a name="input_anyscale_accessrole_custom_policy_name_prefix"></a> [anyscale\_accessrole\_custom\_policy\_name\_prefix](#input\_anyscale\_accessrole\_custom\_policy\_name\_prefix) | (Optional) Name prefix for the Anyscale custom IAM policy.<br/>If `anyscale_accessrole_custom_policy_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-crossacct-custom-policy-` in a local variable.<br/><br/>ex:<pre>anyscale_accessrole_custom_policy_name_prefix = "anyscale-custom-policy-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_cloud_id"></a> [anyscale\_cloud\_id](#input\_anyscale\_cloud\_id) | (Optional) Anyscale Cloud ID.<br/><br/>This is used to tag resources and lock down the cross account access role by Cloud ID. The Cloud ID is not known until the<br/>Cloud is created, so this is an optional variable. If this is provided, the trust policy for the control plane IAM<br/>role will be locked down to the provided Cloud ID. If not provided, the trust policy will be updated to the Anyscale<br/>cloud ID during cloud registration at which point you should re-run this module to update the trust policy and avoid<br/>drift.<br/><br/>If `anyscale_external_id` is provided, this variable is not required except for tagging resources.<br/><br/>ex:<pre>anyscale_cloud_id = "cld_abcdefghijklmnop1234567890"</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_byod_custom_secrets_policy"></a> [anyscale\_cluster\_node\_byod\_custom\_secrets\_policy](#input\_anyscale\_cluster\_node\_byod\_custom\_secrets\_policy) | (Optional) A custom IAM policy to attach to the cluster node role with access to the Secrets Manager secrets.<br/>If provided, this will be used instead of generating a policy automatically, unless you set `create_cluster_node_byod_secrets_policy` to `false`.<br/><br/>ex:<pre>anyscale_cluster_node_byod_custom_secrets_policy = {<br/>    "Version": "2012-10-17",<br/>    "Statement": [<br/>      "Sid": "SecretsManagerGetSecretValue",<br/>      "Effect": "Allow",<br/>      "Action": [<br/>      "secretsmanager:GetSecretValue"<br/>    ],<br/>    "Resource": [<br/>      "arn:aws:secretsmanager:us-east-1:123456789012:secret:my-secret-1",<br/>    ]<br/>  }</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_byod_secret_arns"></a> [anyscale\_cluster\_node\_byod\_secret\_arns](#input\_anyscale\_cluster\_node\_byod\_secret\_arns) | (Optional) A list of Secrets Manager ARNs.<br/>The Secrets Manager secret ARNs that the cluster node role needs access to for BYOD clusters.<br/><br/>ex:<pre>anyscale_cluster_node_secret_arns = [<br/>  "arn:aws:secretsmanager:us-east-1:123456789012:secret:my-secret-1",<br/>  "arn:aws:secretsmanager:us-east-1:123456789012:secret:my-secret-2",<br/>]</pre> | `list(string)` | `[]` | no |
| <a name="input_anyscale_cluster_node_byod_secret_kms_arn"></a> [anyscale\_cluster\_node\_byod\_secret\_kms\_arn](#input\_anyscale\_cluster\_node\_byod\_secret\_kms\_arn) | (Optional) The KMS key ARN that the Secrets Manager secrets are encrypted with.<br/>This is only used if `anyscale_cluster_node_byod_secret_arns` is also provided.<br/><br/>ex:<pre>anyscale_cluster_node_secret_arns = [<br/>  "arn:aws:secretsmanager:us-east-1:123456789012:secret:my-secret-1",<br/>  "arn:aws:secretsmanager:us-east-1:123456789012:secret:my-secret-2",<br/>]<br/>anyscale_cluster_node_secret_kms_arn = "arn:aws:kms:us-east-1:123456789012:key/12345678-1234-1234-1234-123456789012"<br/># checkov:skip=CKV_SECRET_6:Example KMS key ARN in documentation, not a secret</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_byod_secrets_policy_description"></a> [anyscale\_cluster\_node\_byod\_secrets\_policy\_description](#input\_anyscale\_cluster\_node\_byod\_secrets\_policy\_description) | (Optional) Anyscale IAM cluster node Secrets policy description.<br/><br/>ex:<pre>anyscale_cluster_node_secrets_policy_description = "Anyscale Cluster Node Secrets Policy"</pre> | `string` | `"Anyscale Cluster Node Secrets Policy"` | no |
| <a name="input_anyscale_cluster_node_byod_secrets_policy_name"></a> [anyscale\_cluster\_node\_byod\_secrets\_policy\_name](#input\_anyscale\_cluster\_node\_byod\_secrets\_policy\_name) | (Optional) Name for the Anyscale cluster node Secrets IAM policy.<br/><br/>If left `null`, will default to `anyscale_cluster_node_secrets_policy_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_cluster_node_secrets_policy_prefix` variable.<br/><br/>ex:<pre>anyscale_cluster_node_secrets_policy_name = "anyscale-cluster-node-secrets-policy"<br/>#checkov:skip=CKV_SECRET_6:Secret Policy is not a secret'</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_byod_secrets_policy_prefix"></a> [anyscale\_cluster\_node\_byod\_secrets\_policy\_prefix](#input\_anyscale\_cluster\_node\_byod\_secrets\_policy\_prefix) | (Optional) Name prefix for the Anyscale cluster node Secrets IAM policy.<br/><br/>If `anyscale_cluster_node_secrets_policy_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-cluster-node-secrets-` in a local variable.<br/><br/>ex:<pre>anyscale_cluster_node_secrets_policy_prefix = "anyscale-cluster-node-secrets-"<br/>#checkov:skip=CKV_SECRET_6:Secret Name Prefix is not a secret'</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_cloudwatch_policy_description"></a> [anyscale\_cluster\_node\_cloudwatch\_policy\_description](#input\_anyscale\_cluster\_node\_cloudwatch\_policy\_description) | (Optional)<br/>Anyscale IAM cluster node CloudWatch policy description.<br/><br/>ex:<pre>anyscale_cluster_node_cloudwatch_policy_description = "Anyscale cluster node CloudWatch IAM policy"</pre> | `string` | `"Anyscale cluster node CloudWatch IAM policy"` | no |
| <a name="input_anyscale_cluster_node_cloudwatch_policy_name"></a> [anyscale\_cluster\_node\_cloudwatch\_policy\_name](#input\_anyscale\_cluster\_node\_cloudwatch\_policy\_name) | (Optional) Name for the Anyscale cluster node CloudWatch IAM policy.<br/><br/>If left `null`, will default to `anyscale_cluster_node_cloudwatch_policy_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_cluster_node_cloudwatch_policy_name_prefix` variable.<br/><br/>ex:<pre>anyscale_cluster_node_cloudwatch_policy_name = "anyscale-cluster-node-cloudwatch-policy"</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_cloudwatch_policy_prefix"></a> [anyscale\_cluster\_node\_cloudwatch\_policy\_prefix](#input\_anyscale\_cluster\_node\_cloudwatch\_policy\_prefix) | (Optional) Name prefix for the Anyscale cluster node CloudWatch IAM policy.<br/><br/>If `anyscale_cluster_node_cloudwatch_policy_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-cluster-node-cloudwatch-policy-` in a local variable.<br/><br/>ex:<pre>anyscale_cluster_node_cloudwatch_policy_prefix = "anyscale-cluster-node-cloudwatch-policy-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_custom_assume_role_policy"></a> [anyscale\_cluster\_node\_custom\_assume\_role\_policy](#input\_anyscale\_cluster\_node\_custom\_assume\_role\_policy) | (Optional) Anyscale IAM cluster node role custom assume role policy.<br/><br/>This overrides the default assume role policy. It must include the `sts:AssumeRole` action and at a minimum,<br/>needs to include the `ec2.amazonaws.com` service principal. Must be in JSON format.<br/><br/>ex:<pre>anyscale_cluster_node_custom_assume_role_policy = {<br/>  "Version": "2012-10-17",<br/>  "Statement": [<br/>    {<br/>      "Effect": "Allow",<br/>      "Action": [<br/>        "sts:AssumeRole"<br/>      ],<br/>      "Principal": {<br/>        "Service": "ec2.amazonaws.com"<br/>      }<br/>    }<br/>  ]<br/>}</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_custom_policy"></a> [anyscale\_cluster\_node\_custom\_policy](#input\_anyscale\_cluster\_node\_custom\_policy) | (Optional) Anyscale cluster node custom IAM policy.<br/><br/>The module attaches this policy alongside the default cluster node role policies unless you set<br/>`create_cluster_node_custom_policy` to `false`.<br/><br/>Note: Any customizations to the IAM Role need to be carefully tested and Anyscale is not<br/>responsible for any problems that may occur due to misconfiguring the policy and/or Cluster Role.<br/>Must be a valid IAM policy.<br/><br/>ex:<pre>anyscale_cluster_node_custom_policy = {<br/>  "Version": "2012-10-17",<br/>  "Statement": [<br/>    {<br/>      "Sid": "AllowAllActions",<br/>      "Effect": "Allow",<br/>      "Action": "*",<br/>      "Resource": "*"<br/>    }<br/>  ]<br/>}</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_custom_policy_description"></a> [anyscale\_cluster\_node\_custom\_policy\_description](#input\_anyscale\_cluster\_node\_custom\_policy\_description) | (Optional) Anyscale IAM cluster node custom policy description.<br/><br/>ex:<pre>anyscale_cluster_node_custom_policy_description = "Anyscale cluster node custom IAM policy"</pre> | `string` | `"Anyscale cluster node custom IAM policy"` | no |
| <a name="input_anyscale_cluster_node_custom_policy_name"></a> [anyscale\_cluster\_node\_custom\_policy\_name](#input\_anyscale\_cluster\_node\_custom\_policy\_name) | (Optional) Name for the Anyscale cluster node custom IAM policy.<br/><br/>If left `null`, will default to `anyscale_cluster_node_custom_policy_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_cluster_node_custom_policy_name_prefix` variable.<br/><br/>ex:<pre>anyscale_cluster_node_custom_policy_name = "anyscale-clusternode-custom-policy"</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_custom_policy_prefix"></a> [anyscale\_cluster\_node\_custom\_policy\_prefix](#input\_anyscale\_cluster\_node\_custom\_policy\_prefix) | (Optional) Name prefix for the Anyscale cluster node custom IAM policy.<br/><br/>If `anyscale_cluster_node_custom_policy_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-clusternode-custom-policy-` in a local variable.<br/><br/>ex:<pre>anyscale_cluster_node_custom_policy_prefix = "anyscale-clusternode-custom-policy-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_cluster_node_managed_policy_arns"></a> [anyscale\_cluster\_node\_managed\_policy\_arns](#input\_anyscale\_cluster\_node\_managed\_policy\_arns) | (Optional) List of IAM policy ARNs to attach to the role.<br/><br/>This allows custom or managed policies to be attached to the Anyscale Cluster Role which can be used to grant additional permissions.<br/><br/>ex:<pre>anyscale_cluster_node_managed_policy_arns = [<br/>  "arn:aws:iam::aws:policy/AmazonSQSReadOnlyAccess",<br/>  "arn:aws:iam::aws:policy/AmazonS3ReadOnlyAccess"<br/>]</pre> | `list(string)` | `[]` | no |
| <a name="input_anyscale_cluster_node_role_description"></a> [anyscale\_cluster\_node\_role\_description](#input\_anyscale\_cluster\_node\_role\_description) | (Optional) The IAM Role description for the Anyscale Cluster Node Role.<br/><br/>This role is used by compute resources to access resources within an AWS account.<br/><br/>ex:<pre>anyscale_cluster_node_role_description = "Anyscale cluster node role"</pre> | `string` | `"Anyscale cluster node role"` | no |
| <a name="input_anyscale_custom_s3_policy"></a> [anyscale\_custom\_s3\_policy](#input\_anyscale\_custom\_s3\_policy) | (Optional) A valid bucket policy in JSON.<br/><br/>This will be an additional S3 bucket policy to the required Anyscale policy.<br/>For more information about building AWS IAM policy documents with Terraform, see the AWS IAM Policy Document Guide.<br/>And for more additional examples, please look at the s3-policy sub-module examples folder.<br/><br/>ex:<pre>data "aws_iam_policy_document" "bucket_policy" {<br/>statement {<br/>    principals {<br/>      type        = "AWS"<br/>      identifiers = [aws_iam_role.this.arn]<br/>    }<br/><br/>  actions = [<br/>    "s3:ListBucket",<br/>  ]<br/><br/>  resources = [<br/>    "module.aws_anyscale_s3.s3_bucket_arn,<br/>  ]<br/>}<br/>anyscale_custom_s3_policy = data.aws_iam_policy_document.bucket_policy.json</pre> | `string` | `null` | no |
| <a name="input_anyscale_deploy_env"></a> [anyscale\_deploy\_env](#input\_anyscale\_deploy\_env) | (Optional) Anyscale deployment environment.<br/>Used in resource names and tags.<br/><br/>ex:<pre>anyscale_deploy_env = "production"</pre> | `string` | `"production"` | no |
| <a name="input_anyscale_efs_name"></a> [anyscale\_efs\_name](#input\_anyscale\_efs\_name) | (Optional) Elastic file system name.<br/><br/>Will default to `efs_anyscale` if this var `null` and anyscale\_cloud\_id is also `null`.<br/><br/>ex:<pre>anyscale_efs_name = "anyscale-efs"</pre> | `string` | `null` | no |
| <a name="input_anyscale_efs_tags"></a> [anyscale\_efs\_tags](#input\_anyscale\_efs\_tags) | (Optional) A map of tags for EFS resources.<br/><br/>Duplicate tags found in the "tags" variable will get duplicated on the resource.<br/><br/>ex:<pre>anyscale_efs_tags = {<br/>  "purpose" : "storage",<br/>  "criticality" : "critical"<br/>}</pre>Default is an empty map. | `map(string)` | `{}` | no |
| <a name="input_anyscale_external_id"></a> [anyscale\_external\_id](#input\_anyscale\_external\_id) | (Optional) A string that will be used for the IAM trust policy.<br/><br/>If this is provided, the trust policy for the control plane IAM role will be locked down to the provided external ID.<br/>If not provided, the trust policy will be updated to the Anyscale cloud ID during cloud registration<br/>at which point you should re-run this module to update the trust policy and avoid drift.<br/><br/>If this is provided, you must also set `anyscale_org_id` which will be prepended to the external ID.<br/><br/>ex:<pre>anyscale_external_id = "external-id-12345"</pre> | `string` | `null` | no |
| <a name="input_anyscale_gateway_vpc_endpoints"></a> [anyscale\_gateway\_vpc\_endpoints](#input\_anyscale\_gateway\_vpc\_endpoints) | (Optional) A map of Gateway VPC Endpoints to provision into the VPC.<br/><br/>This is a map of objects with the following attributes:<br/>- `name`: Short service name (either "s3" or "dynamodb")<br/>- `policy` = A policy (as JSON string) to attach to the endpoint that controls access to the service. May be `null` for full access.<br/><br/>See the submodule variable for additional examples.<br/><br/>It is Anyscale's recommendation to have an S3 VPC Endpoint to minimize S3 costs and maximize S3 performance.<br/><br/>Set to an empty map `{}` to skip creating VPC Endpoints.<br/><br/>ex:<pre>anyscale_gateway_vpc_endpoints = {<br/>  "s3" = {<br/>    name   = "s3"<br/>    policy = null<br/>  }<br/>}</pre> | <pre>map(object({<br/>    name   = string<br/>    policy = string<br/>  }))</pre> | <pre>{<br/>  "s3": {<br/>    "name": "s3",<br/>    "policy": null<br/>  }<br/>}</pre> | no |
| <a name="input_anyscale_iam_access_role_name"></a> [anyscale\_iam\_access\_role\_name](#input\_anyscale\_iam\_access\_role\_name) | (Optional, forces creation of new resource) The name of the Anyscale IAM access role.<br/><br/>If left `null`, the name will default to `anyscale_iam_access_role_name_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_iam_access_role_name_prefix` variable.<br/><br/>ex:<pre>anyscale_iam_access_role_name = "anyscale-iam-crossacct-role"</pre> | `string` | `null` | no |
| <a name="input_anyscale_iam_access_role_name_prefix"></a> [anyscale\_iam\_access\_role\_name\_prefix](#input\_anyscale\_iam\_access\_role\_name\_prefix) | (Optional, forces creation of new resource) The prefix for the Anyscale IAM access role.<br/><br/>If `anyscale_iam_access_role_name_prefix` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/><br/>Default is `null` but is set to `anyscale-iam-role-` in a local variable.<br/><br/>ex:<pre>anyscale_iam_access_role_name_prefix = "anyscale-crossacct-role-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_iam_cluster_node_role_name"></a> [anyscale\_iam\_cluster\_node\_role\_name](#input\_anyscale\_iam\_cluster\_node\_role\_name) | (Optional, forces creation of new resource) The name of the Anyscale IAM cluster node role.<br/><br/>If left `null`, will default to `anyscale_iam_access_role_name_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_iam_cluster_node_role_name_prefix` variable.<br/><br/>ex:<pre>anyscale_iam_cluster_node_role_name = "anyscale-cluster-node-role"</pre> | `string` | `null` | no |
| <a name="input_anyscale_iam_cluster_node_role_name_prefix"></a> [anyscale\_iam\_cluster\_node\_role\_name\_prefix](#input\_anyscale\_iam\_cluster\_node\_role\_name\_prefix) | (Optional, forces creation of new resource) The prefix of the Anyscale Cluster Node IAM role.<br/><br/>If `anyscale_iam_cluster_node_role_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-cluster-node-` in a local variable.<br/><br/>ex:<pre>anyscale_iam_cluster_node_role_name_prefix = "anyscale-cluster-node-role-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_iam_s3_policy_description"></a> [anyscale\_iam\_s3\_policy\_description](#input\_anyscale\_iam\_s3\_policy\_description) | (Optional) Anyscale S3 access IAM policy description.<br/><br/>ex:<pre>anyscale_iam_s3_policy_description = "Anyscale S3 Access IAM Policy"</pre> | `string` | `"Anyscale S3 Access IAM Policy"` | no |
| <a name="input_anyscale_iam_s3_policy_name"></a> [anyscale\_iam\_s3\_policy\_name](#input\_anyscale\_iam\_s3\_policy\_name) | (Optional) Name for the Anyscale S3 access IAM policy.<br/><br/>If left `null`, will default to `anyscale_iam_s3_policy_name_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_iam_s3_policy_name_prefix` variable.<br/><br/>ex:<pre>anyscale_iam_s3_policy_name = "anyscale-iam-s3-policy"</pre> | `string` | `null` | no |
| <a name="input_anyscale_iam_s3_policy_name_prefix"></a> [anyscale\_iam\_s3\_policy\_name\_prefix](#input\_anyscale\_iam\_s3\_policy\_name\_prefix) | (Optional) Name prefix for the Anyscale S3 access IAM policy.<br/><br/>If `anyscale_iam_s3_policy_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-iam-s3-` in a local variable.<br/><br/>ex:<pre>anyscale_iam_s3_policy_name_prefix = "anyscale-iam-s3-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_iam_tags"></a> [anyscale\_iam\_tags](#input\_anyscale\_iam\_tags) | (Optional) A map of tags for IAM resources.<br/><br/>Duplicate tags found in the "tags" variable will get duplicated on the resources.<br/><br/>ex:<pre>anyscale_iam_tags = {<br/>  "purpose" : "iam",<br/>  "criticality" : "critical"<br/>}</pre> | `map(string)` | `{}` | no |
| <a name="input_anyscale_machine_pool_ingress_cidr_ranges"></a> [anyscale\_machine\_pool\_ingress\_cidr\_ranges](#input\_anyscale\_machine\_pool\_ingress\_cidr\_ranges) | (Optional) List of CIDR ranges to allow ingress from machine pools.<br/><br/>**IMPORTANT**: Due to AWS security group limits (60 rules max) and the number of port ranges (22),<br/>this variable is limited to a maximum of 2 CIDR ranges. With 3 or more CIDR ranges, you would exceed<br/>the AWS security group rule limit (22 port ranges × 3 CIDR ranges = 66 rules > 60 limit).<br/><br/>ex:<pre>anyscale_machine_pool_ingress_cidr_ranges = ["10.100.10.10/32", "10.100.10.11/32"]</pre> | `list(string)` | `[]` | no |
| <a name="input_anyscale_machine_pool_security_group_name"></a> [anyscale\_machine\_pool\_security\_group\_name](#input\_anyscale\_machine\_pool\_security\_group\_name) | (Optional) Name for the machine pool security group.<br/><br/>If left `null`, will default to `anyscale_machine_pool_security_group_name_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_machine_pool_security_group_name_prefix` variable.<br/><br/>ex:<pre>anyscale_machine_pool_security_group_name = "anyscale-machine-pool-sg"</pre> | `string` | `null` | no |
| <a name="input_anyscale_machine_pool_security_group_name_prefix"></a> [anyscale\_machine\_pool\_security\_group\_name\_prefix](#input\_anyscale\_machine\_pool\_security\_group\_name\_prefix) | (Optional) Name prefix for the machine pool security group.<br/><br/>If `anyscale_machine_pool_security_group_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-machine-pool-sg-` in a local variable.<br/><br/>ex:<pre>anyscale_machine_pool_security_group_name_prefix = "anyscale-machine-pool-sg-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_memorydb_acl_name"></a> [anyscale\_memorydb\_acl\_name](#input\_anyscale\_memorydb\_acl\_name) | (Optional) The name of the MemoryDB ACL.<br/><br/>If left `null`, will default to `anyscale_memorydb_acl_name_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_memorydb_acl_name_prefix` variable.<br/><br/>ex:<pre>anyscale_memorydb_acl_name = "anyscale-memorydb-acl"</pre> | `string` | `null` | no |
| <a name="input_anyscale_memorydb_acl_name_prefix"></a> [anyscale\_memorydb\_acl\_name\_prefix](#input\_anyscale\_memorydb\_acl\_name\_prefix) | (Optional) The prefix of the MemoryDB ACL.<br/><br/>If `anyscale_memorydb_acl_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `memorydb-acl-` in a local variable.<br/><br/>ex:<pre>anyscale_memorydb_acl_name_prefix = "anyscale-memorydb-acl-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_memorydb_cluster_description"></a> [anyscale\_memorydb\_cluster\_description](#input\_anyscale\_memorydb\_cluster\_description) | (Optional) The description of the MemoryDB cluster.<br/><br/>ex:<pre>anyscale_memorydb_cluster_description = "Anyscale MemoryDB cluster"</pre> | `string` | `"Anyscale MemoryDB Cluster"` | no |
| <a name="input_anyscale_memorydb_cluster_name"></a> [anyscale\_memorydb\_cluster\_name](#input\_anyscale\_memorydb\_cluster\_name) | (Optional) The name of the MemoryDB cluster.<br/><br/>If left `null`, will default to `anyscale_memorydb_cluster_name` or `common_prefix`.<br/>If provided, overrides the `anyscale_memorydb_cluster_name` variable.<br/><br/>ex:<pre>anyscale_memorydb_cluster_name = "anyscale-memorydb-cluster"</pre> | `string` | `null` | no |
| <a name="input_anyscale_memorydb_cluster_name_prefix"></a> [anyscale\_memorydb\_cluster\_name\_prefix](#input\_anyscale\_memorydb\_cluster\_name\_prefix) | (Optional) The prefix of the MemoryDB cluster.<br/><br/>If `anyscale_memorydb_cluster_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-memorydb-cluster-` in a local variable.<br/><br/>ex:<pre>anyscale_memorydb_cluster_name_prefix = "anyscale-memorydb-cluster-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_memorydb_parameter_group_description"></a> [anyscale\_memorydb\_parameter\_group\_description](#input\_anyscale\_memorydb\_parameter\_group\_description) | (Optional) The description of the MemoryDB parameter group.<br/><br/>ex:<pre>anyscale_memorydb_parameter_group_description = "Anyscale MemoryDB Parameter Group"</pre> | `string` | `"Anyscale MemoryDB Parameter Group"` | no |
| <a name="input_anyscale_memorydb_parameter_group_name"></a> [anyscale\_memorydb\_parameter\_group\_name](#input\_anyscale\_memorydb\_parameter\_group\_name) | (Optional) The name of the MemoryDB parameter group.<br/><br/>If left `null`, will default to `anyscale_memorydb_parameter_group_name_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_memorydb_parameter_group_name_prefix` variable.<br/><br/>ex:<pre>memorydb_parameter_group_name = "anyscale-memorydb-parameter-group"</pre> | `string` | `null` | no |
| <a name="input_anyscale_memorydb_parameter_group_name_prefix"></a> [anyscale\_memorydb\_parameter\_group\_name\_prefix](#input\_anyscale\_memorydb\_parameter\_group\_name\_prefix) | (Optional) The prefix of the MemoryDB parameter group.<br/><br/>If `anyscale_memorydb_parameter_group_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-memorydb-parameter-group-` in a local variable.<br/><br/>ex:<pre>anyscale_memorydb_parameter_group_name_prefix = "anyscale-memorydb-parameter-group-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_memorydb_subnet_group_description"></a> [anyscale\_memorydb\_subnet\_group\_description](#input\_anyscale\_memorydb\_subnet\_group\_description) | (Optional) The description of the MemoryDB subnet group.<br/><br/>ex:<pre>anyscale_memorydb_subnet_group_description = "Anyscale MemoryDB Subnet Group"</pre> | `string` | `"Anyscale MemoryDB Subnet Group"` | no |
| <a name="input_anyscale_memorydb_subnet_group_name"></a> [anyscale\_memorydb\_subnet\_group\_name](#input\_anyscale\_memorydb\_subnet\_group\_name) | (Optional) The name of the MemoryDB subnet group.<br/><br/>If left `null`, will default to `anyscale_memorydb_subnet_group_name_prefix` or `common_prefix`.<br/>If provided, overrides the `memorydb_subnet_group_name_prefix` variable.<br/><br/>ex:<pre>anyscale_memorydb_subnet_group_name = "anyscale-memorydb-subnet-group"</pre> | `string` | `null` | no |
| <a name="input_anyscale_memorydb_subnet_group_name_prefix"></a> [anyscale\_memorydb\_subnet\_group\_name\_prefix](#input\_anyscale\_memorydb\_subnet\_group\_name\_prefix) | (Optional) The prefix of the MemoryDB subnet group.<br/><br/>If `anyscale_memorydb_subnet_group_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `memorydb-subnet-group-` in a local variable.<br/><br/>ex:<pre>anyscale_memorydb_subnet_group_name_prefix = "anyscale-memorydb-subnet-group-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_memorydb_tags"></a> [anyscale\_memorydb\_tags](#input\_anyscale\_memorydb\_tags) | (Optional) A map of tags for MemoryDB resources.<br/><br/>Duplicate tags found in the "tags" variable will get duplicated on the resource.<br/><br/>ex:<pre>anyscale_memorydb_tags = {<br/>  "purpose" : "memorydb",<br/>  "criticality" : "critical"<br/>}</pre>Default is an empty map. | `map(string)` | `{}` | no |
| <a name="input_anyscale_org_id"></a> [anyscale\_org\_id](#input\_anyscale\_org\_id) | (Optional) Anyscale Organization ID.<br/><br/>This is used to tag resources with the organization ID.<br/><br/>ex:<pre>anyscale_org_id = "org_abcdefghijklmn1234567890"</pre> | `string` | `null` | no |
| <a name="input_anyscale_s3_bucket_name"></a> [anyscale\_s3\_bucket\_name](#input\_anyscale\_s3\_bucket\_name) | (Optional - forces new resource) S3 Bucket Name.<br/><br/>The name of the bucket used to store Anyscale related logs and other shared resources.<br/>If left `null`, will default to `anyscale_s3_bucket_prefix` or `common_prefix`.<br/>If provided, overrides the `anyscale_s3_bucket_prefix` variable.<br/><br/>ex:<pre>anyscale_s3_bucket_name = "anyscale-s3-bucket"</pre> | `string` | `null` | no |
| <a name="input_anyscale_s3_bucket_namespace"></a> [anyscale\_s3\_bucket\_namespace](#input\_anyscale\_s3\_bucket\_namespace) | (Optional) S3 Bucket Namespace.<br/><br/>The namespace for the S3 bucket. Valid values are `global` and `account-regional`.<br/>When set to `account-regional`, the bucket is created in your account's regional namespace,<br/>where names are guaranteed unique within your account. AWS appends the account-regional suffix<br/>to the bucket name.<br/><br/>ex:<pre>anyscale_s3_bucket_namespace = "account-regional"</pre> | `string` | `"global"` | no |
| <a name="input_anyscale_s3_bucket_prefix"></a> [anyscale\_s3\_bucket\_prefix](#input\_anyscale\_s3\_bucket\_prefix) | (Optional - forces new resource) S3 Bucket name prefix.<br/><br/>Creates a unique bucket name beginning with the specified prefix.<br/>If `anyscale_s3_bucket_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-` in a local variable.<br/><br/>ex:<pre>anyscale_s3_bucket_prefix = "anyscale-s3-bucket-"</pre> | `string` | `null` | no |
| <a name="input_anyscale_s3_force_destroy"></a> [anyscale\_s3\_force\_destroy](#input\_anyscale\_s3\_force\_destroy) | (Optional) S3 Bucket Force Destroy.<br/><br/>Deterimines if objects from the bucket can be destroyed without error.<br/>If set to true and bucket is destroyed, objects are not recoverable.<br/><br/>Note: With the default of `false`, you need to empty the bucket if there are objects before `terraform destroy` can be completed succesfully.<br/><br/>ex:<pre>anyscale_s3_force_destroy = true</pre> | `bool` | `false` | no |
| <a name="input_anyscale_s3_lifecycle_rule"></a> [anyscale\_s3\_lifecycle\_rule](#input\_anyscale\_s3\_lifecycle\_rule) | (Optional) S3 Lifecycle Rule.<br/><br/>List of maps containing configuration of object lifecycle management.<br/><br/>ex:<pre>anyscale_s3_lifecycle_rule = [<br/>  {<br/>    id      = "log"<br/>    enabled = true<br/>    filter = {<br/>      prefix = "log1/"<br/>    }<br/>    transition = [<br/>      {<br/>        days          = 30<br/>        storage_class = "ONEZONE_IA"<br/>      }, {<br/>        days          = 60<br/>        storage_class = "GLACIER"<br/>      }<br/>    ]<br/>    noncurrent_version_transition = [<br/>      {<br/>        days          = 30<br/>        storage_class = "STANDARD_IA"<br/>      },<br/>    ]<br/>  }<br/>]</pre>Default is an empty list. | `any` | `[]` | no |
| <a name="input_anyscale_s3_server_side_encryption"></a> [anyscale\_s3\_server\_side\_encryption](#input\_anyscale\_s3\_server\_side\_encryption) | (Optional) S3 Bucket Server Side Encryption.<br/><br/>Configuration to enforce server side encryption (KMS or AES256).<br/>If you are using KMS, you must proivde the KMS Key ID.<br/><br/>ex using KMS:<pre>anyscale_s3_server_side_encryption = {<br/>  kms_master_key_id = "1234abcd-12ab-34cd-56ef-1234567890ab"<br/>  sse_algorithm     = "aws:kms"<br/>}</pre>ex using AES256:<pre>anyscale_s3_server_side_encryption = {<br/>  sse_algorithm = "AES256"<br/>}</pre> | `map(string)` | <pre>{<br/>  "sse_algorithm": "AES256"<br/>}</pre> | no |
| <a name="input_anyscale_s3_tags"></a> [anyscale\_s3\_tags](#input\_anyscale\_s3\_tags) | (Optional) A map of tags for S3 resources.<br/><br/>Duplicate tags found in the "tags" variable will get duplicated on the resource.<br/><br/>ex:<pre>anyscale_iam_tags = {<br/>  "purpose" : "storage",<br/>  "criticality" : "critical"<br/>}</pre> | `map(string)` | `{}` | no |
| <a name="input_anyscale_securitygroup_tags"></a> [anyscale\_securitygroup\_tags](#input\_anyscale\_securitygroup\_tags) | (Optional) A map of tags for Security Group resources.<br/><br/>Duplicate tags found in the "tags" variable will get duplicated on the resource.<br/><br/>ex:<pre>anyscale_securitygroup_tags = {<br/>  "purpose" : "security",<br/>  "criticality" : "critical"<br/>}</pre>Default is an empty map. | `map(string)` | `{}` | no |
| <a name="input_anyscale_servicesv2_create_elb_service_linked_role"></a> [anyscale\_servicesv2\_create\_elb\_service\_linked\_role](#input\_anyscale\_servicesv2\_create\_elb\_service\_linked\_role) | (Optional) Determines if the ELB service linked role is created.<br/><br/>ex:<pre>anyscale_servicesv2_create_elb_service_linked_role = true</pre> | `bool` | `true` | no |
| <a name="input_anyscale_vpc_availability_zone_ids"></a> [anyscale\_vpc\_availability\_zone\_ids](#input\_anyscale\_vpc\_availability\_zone\_ids) | (Optional) A list of Availability Zone IDs for the subnets this module creates, including subnets it creates in an existing VPC. It does not apply to existing subnets passed in by ID.<br/><br/>Entry N is the zone for public subnet N and private subnet N. The list needs one zone for each subnet in the longer of the public and private subnet lists.<br/>A zone ID names the same physical zone in every AWS account, while a zone name can map to a different physical zone in another account. Use an ID from a zone that needs no opt-in, such as `usw2-az1`; any other ID, such as a Local Zone ID, fails the plan with an `Invalid index` error. Set only one of `anyscale_vpc_availability_zone_ids` and `anyscale_vpc_availability_zones`.<br/>If both lists are empty, uses the first Availability Zones in the region by name, one for each subnet.<br/>For subnets that already exist, list their current zones in the same order as the CIDR lists. This also stops a zone that AWS adds later from moving them. Any other zone or order deletes and recreates the subnets that move, with new IDs, along with their NAT gateways, and can replace all the EFS mount targets. First unmount EFS and remove anything else that uses those subnets, including instances, load balancers and a MemoryDB cluster, or the apply can fail partway. Removing the cluster deletes its data, so take a snapshot before that. Afterwards, update the Anyscale Cloud with the new subnet IDs.<br/><br/>ex:<pre>anyscale_vpc_availability_zone_ids = ["usw2-az1", "usw2-az2", "usw2-az3"]</pre> | `list(string)` | `[]` | no |
| <a name="input_anyscale_vpc_availability_zones"></a> [anyscale\_vpc\_availability\_zones](#input\_anyscale\_vpc\_availability\_zones) | (Optional) A list of Availability Zone names for the subnets this module creates, including subnets it creates in an existing VPC. It does not apply to existing subnets passed in by ID.<br/><br/>Entry N is the zone for public subnet N and private subnet N. The list needs one zone for each subnet in the longer of the public and private subnet lists.<br/>Zone names can map to different physical zones in different AWS accounts. Use `anyscale_vpc_availability_zone_ids` instead to select the same physical zones in every account. Set only one of the two lists.<br/>If both lists are empty, uses the first Availability Zones in the region by name, one for each subnet.<br/>For subnets that already exist, list their current zones in the same order as the CIDR lists. This also stops a zone that AWS adds later from moving them. Any other zone or order deletes and recreates the subnets that move, with new IDs, along with their NAT gateways, and can replace all the EFS mount targets. First unmount EFS and remove anything else that uses those subnets, including instances, load balancers and a MemoryDB cluster, or the apply can fail partway. Removing the cluster deletes its data, so take a snapshot before that. Afterwards, update the Anyscale Cloud with the new subnet IDs.<br/><br/>ex:<pre>anyscale_vpc_availability_zones = ["us-west-2a", "us-west-2b", "us-west-2c"]</pre> | `list(string)` | `[]` | no |
| <a name="input_anyscale_vpc_cidr_block"></a> [anyscale\_vpc\_cidr\_block](#input\_anyscale\_vpc\_cidr\_block) | (Optional) The IPv4 CIDR block for the VPC.<br/>The CIDR block can be explicitly set or it can be derived from IPAM using `ipv4_netmask_length` & `ipv4_ipam_pool_id`.<br/><br/>ex:<pre>anyscale_vpc_cidr_block = "10.0.0.0/16"</pre> | `string` | `"10.0.0.0/16"` | no |
| <a name="input_anyscale_vpc_name"></a> [anyscale\_vpc\_name](#input\_anyscale\_vpc\_name) | (Optional) VPC name.<br/><br/>If provided, will create a VPC with this name.<br/>Defaults to `vpc_<anyscale_cloud_id>` in a local variable if not provided.<br/><br/>ex:<pre>anyscale_vpc_name = "anyscale-vpc"</pre> | `string` | `null` | no |
| <a name="input_anyscale_vpc_private_subnet_tags"></a> [anyscale\_vpc\_private\_subnet\_tags](#input\_anyscale\_vpc\_private\_subnet\_tags) | (Optional) A map of tags for private subnets.<br/><br/>Duplicate tags found in the `tags` or `anyscale_vpc_tags` variables will get duplicated on the resource.<br/><br/>ex:<pre>anyscale_vpc_private_subnet_tags = {<br/>  "purpose" : "networking",<br/>  "criticality" : "critical"<br/>}</pre> | `map(string)` | `{}` | no |
| <a name="input_anyscale_vpc_private_subnets"></a> [anyscale\_vpc\_private\_subnets](#input\_anyscale\_vpc\_private\_subnets) | (Optional) A list of private subnets inside the VPC.<br/><br/>If this variable is provided, private subnets will be created with these CIDR blocks.<br/><br/>ex:<pre>anyscale_vpc_private_subnets = [<br/>  "10.0.121.0/24",<br/>  "10.0.122.0/24",<br/>  "10.0.123.0/24"<br/>]</pre> | `list(string)` | `[]` | no |
| <a name="input_anyscale_vpc_public_subnet_tags"></a> [anyscale\_vpc\_public\_subnet\_tags](#input\_anyscale\_vpc\_public\_subnet\_tags) | (Optional) A map of tags for public subnets.<br/><br/>Duplicate tags found in the `tags` or `anyscale_vpc_tags` variables will get duplicated on the resource.<br/><br/>ex:<pre>anyscale_vpc_public_subnet_tags = {<br/>  "purpose" : "networking",<br/>  "criticality" : "critical"<br/>}</pre> | `map(string)` | `{}` | no |
| <a name="input_anyscale_vpc_public_subnets"></a> [anyscale\_vpc\_public\_subnets](#input\_anyscale\_vpc\_public\_subnets) | (Optional) A list of public subnets inside the VPC.<br/><br/>If this variable is provided, public subnets will be created with these CIDR blocks.<br/><br/>ex:<pre>anyscale_vpc_public_subnets = [<br/>  "10.0.21.0/24",<br/>  "10.0.22.0/24",<br/>  "10.0.23.0/24"<br/>]</pre> | `list(string)` | `[]` | no |
| <a name="input_anyscale_vpc_tags"></a> [anyscale\_vpc\_tags](#input\_anyscale\_vpc\_tags) | (Optional) A map of tags for VPC resources.<br/><br/>Duplicate tags found in the "tags" variable will get duplicated on the resource.<br/><br/>ex:<pre>anyscale_vpc_tags = {<br/>  "purpose" : "networking",<br/>  "criticality" : "critical"<br/>}</pre> | `map(string)` | `{}` | no |
| <a name="input_common_prefix"></a> [common\_prefix](#input\_common\_prefix) | (Optional) Common prefix.<br/><br/>A common prefix to add to resources created (where prefixes are allowed).<br/>If paired with `use_common_name`, this will apply to all resources.<br/>If this is not paired with `use_common_name`, this applies to:<br/>  - S3 Buckets<br/>  - IAM Resources<br/>  - Security Groups<br/>Resource specific prefixes override this variable.<br/>Max length is 30 characters.<br/><br/>ex:<pre>common_prefix = "anyscale-"</pre> | `string` | `null` | no |
| <a name="input_create_anyscale_access_custom_policy"></a> [create\_anyscale\_access\_custom\_policy](#input\_create\_anyscale\_access\_custom\_policy) | (Optional) Determines whether to create the custom IAM policy for the Anyscale access role.<br/><br/>Set this to `true` if Terraform cannot determine at plan time whether the policy JSON is null.<br/>This avoids an `Invalid count argument` error.<br/><br/>- `null`: create the policy if `anyscale_accessrole_custom_policy` is set.<br/>- `true`: create the policy. `anyscale_accessrole_custom_policy` is then required.<br/>- `false`: don't create the policy, even if `anyscale_accessrole_custom_policy` is set.<br/><br/>The value must be known at plan time. Default is `null`.<br/><br/>ex:<pre>create_anyscale_access_custom_policy = true</pre> | `bool` | `null` | no |
| <a name="input_create_cluster_node_byod_secrets_policy"></a> [create\_cluster\_node\_byod\_secrets\_policy](#input\_create\_cluster\_node\_byod\_secrets\_policy) | (Optional) Determines whether to create the Secrets Manager IAM policy for the cluster node role.<br/><br/>Set this to `true` if Terraform cannot determine at plan time whether the policy JSON is null or the list of secret ARNs is empty.<br/>This avoids an `Invalid count argument` error.<br/><br/>- `null`: create the policy if `anyscale_cluster_node_byod_secret_arns` or `anyscale_cluster_node_byod_custom_secrets_policy` is set.<br/>- `true`: create the policy. One of those two variables is then required.<br/>- `false`: don't create the policy, even if one of them is set.<br/><br/>The value must be known at plan time. Default is `null`.<br/><br/>ex:<pre>create_cluster_node_byod_secrets_policy = true</pre> | `bool` | `null` | no |
| <a name="input_create_cluster_node_cloudwatch_policy"></a> [create\_cluster\_node\_cloudwatch\_policy](#input\_create\_cluster\_node\_cloudwatch\_policy) | (Optional) Create the Anyscale Cluster Node Cloudwatch Policy<br/>Determines whether to create the CloudWatch IAM policy for the cluster node role.<br/><br/>ex:<pre>create_cluster_node_cloudwatch_policy = true</pre> | `bool` | `false` | no |
| <a name="input_create_cluster_node_custom_policy"></a> [create\_cluster\_node\_custom\_policy](#input\_create\_cluster\_node\_custom\_policy) | (Optional) Determines whether to create the custom IAM policy for the cluster node role.<br/><br/>Set this to `true` if Terraform cannot determine at plan time whether the policy JSON is null.<br/>This avoids an `Invalid count argument` error.<br/><br/>- `null`: create the policy if `anyscale_cluster_node_custom_policy` is set.<br/>- `true`: create the policy. `anyscale_cluster_node_custom_policy` is then required.<br/>- `false`: don't create the policy, even if `anyscale_cluster_node_custom_policy` is set.<br/><br/>The value must be known at plan time. Default is `null`.<br/><br/>ex:<pre>create_cluster_node_custom_policy = true</pre> | `bool` | `null` | no |
| <a name="input_create_efs_resources"></a> [create\_efs\_resources](#input\_create\_efs\_resources) | (Optional) Create EFS resources.<br/><br/>If set to `true`, EFS resources will be created. NFS is optional and is used for shared cluster<br/>storage.<br/><br/>ex:<pre>create_efs_resources = true</pre> | `bool` | `true` | no |
| <a name="input_create_memorydb_resources"></a> [create\_memorydb\_resources](#input\_create\_memorydb\_resources) | (Optional) Determines whether to create the MemoryDB resources.<br/><br/>ex:<pre>create_memorydb_resources = true</pre> | `bool` | `false` | no |
| <a name="input_efs_creation_token"></a> [efs\_creation\_token](#input\_efs\_creation\_token) | (Optional) A unique token for EFS creation.<br/><br/>The token is used as reference when creating the Elastic File System to ensure idempotent file system creation.<br/>Default is `null` which forces Terraform to generate it.<br/><br/>ex:<pre>efs_creation_token = "anyscale-efs-token-1234567890"</pre> | `string` | `null` | no |
| <a name="input_efs_kms_key_id"></a> [efs\_kms\_key\_id](#input\_efs\_kms\_key\_id) | (Optional) The KMS key ID used to encrypt the Elastic File System.<br/><br/>If not provided, the default AWS managed key will be used.<br/><br/>ex:<pre>efs_kms_key_id = "1234abcd-12ab-34cd-56ef-1234567890ab"</pre> | `string` | `null` | no |
| <a name="input_efs_lifecycle_transition_to_ia"></a> [efs\_lifecycle\_transition\_to\_ia](#input\_efs\_lifecycle\_transition\_to\_ia) | (Optional) EFS Lifecycle Transition to Infrequent Access.<br/><br/>Indicates how long it takes to transition files to Infrequent Access storage class.<br/>No value, or an empty list, means never.<br/>Must either be an empty list or one of "AFTER\_7\_DAYS", "AFTER\_14\_DAYS", "AFTER\_30\_DAYS", "AFTER\_60\_DAYS", "AFTER\_90\_DAYS".<br/>Default is `AFTER_60_DAYS` which will transition to IA after 60 days.<br/><br/>ex:<pre>efs_lifecycle_transition_to_ia = ["AFTER_60_DAYS"]</pre> | `list(string)` | <pre>[<br/>  "AFTER_60_DAYS"<br/>]</pre> | no |
| <a name="input_efs_lifecycle_transition_to_primary_storage_class"></a> [efs\_lifecycle\_transition\_to\_primary\_storage\_class](#input\_efs\_lifecycle\_transition\_to\_primary\_storage\_class) | (Optional) EFS Lifecycle Transition to Primary Storage.<br/><br/>Indicates the policy used to transition a file from Infrequent Access (IA) storage to primary storage.<br/>Must either be an empty list or `AFTER_1_ACCESS`.<br/><br/>ex:<pre>efs_lifecycle_transition_to_primary_storage_class = ["AFTER_1_ACCESS"]</pre> | `list(string)` | <pre>[<br/>  "AFTER_1_ACCESS"<br/>]</pre> | no |
| <a name="input_existing_s3_bucket_arn"></a> [existing\_s3\_bucket\_arn](#input\_existing\_s3\_bucket\_arn) | (Optional) The name of an existing S3 bucket that you'd like to use.<br/><br/>Please make sure that it meets the minimum requirements for Anyscale including:<br/>  - Bucket Policy<br/>  - CORS Policy<br/>  - Encryption configuration<br/><br/>ex:<pre>existing_s3_bucket_arn = "arn:aws:s3:::anyscale-s3-bucket"</pre> | `string` | `null` | no |
| <a name="input_existing_vpc_id"></a> [existing\_vpc\_id](#input\_existing\_vpc\_id) | (Optional) An existing VPC ID.<br/><br/>If provided, this will skip creating resources a new VPC with the Anyscale VPC module.<br/>Subnet IDs are also required if this is provided.<br/><br/>ex:<pre>existing_vpc_id = "vpc-1234567890"</pre> | `string` | `null` | no |
| <a name="input_existing_vpc_private_route_table_ids"></a> [existing\_vpc\_private\_route\_table\_ids](#input\_existing\_vpc\_private\_route\_table\_ids) | (Optional) Existing VPC Private Route Table IDs.<br/><br/>If provided, this will map new private subnets to these route table IDs.<br/>If no new subnets are created, these route tables will be used to create VPC Endpoint(s).<br/><br/>ex:<pre>existing_vpc_private_route_table_ids = ["rtb-1234567890", "rtb-0987654321"]</pre> | `list(string)` | `[]` | no |
| <a name="input_existing_vpc_public_route_table_ids"></a> [existing\_vpc\_public\_route\_table\_ids](#input\_existing\_vpc\_public\_route\_table\_ids) | (Optional) Existing VPC Public Route Table IDs.<br/><br/>If provided, these route tables will be used to create VPC Endpoint(s).<br/><br/>ex:<pre>existing_vpc_public_route_table_ids = ["rtb-1234567890", "rtb-0987654321"]</pre> | `list(string)` | `[]` | no |
| <a name="input_existing_vpc_subnet_ids"></a> [existing\_vpc\_subnet\_ids](#input\_existing\_vpc\_subnet\_ids) | (Optional) Existing subnet IDs.<br/><br/>If provided, this will skip creating a new VPC with the Anyscale VPC module.<br/>The variable `existing_vpc_id` also needs to be provided.<br/><br/>ex:<pre>existing_vpc_subnet_ids = ["subnet-1234567890", "subnet-0987654321"]</pre> | `list(string)` | `[]` | no |
| <a name="input_random_name_suffix_length"></a> [random\_name\_suffix\_length](#input\_random\_name\_suffix\_length) | (Optional) Random name suffix length.<br/><br/>Determines the random suffix length that is used to generate a common name.<br/>Certain AWS resources have a hard limit on name lengths and this will allow<br/>the ability to control how many characters are added as a suffix.<br/>Must be >= 2 and <= 30.<br/><br/>ex:<pre>random_name_suffix_length = 6</pre> | `number` | `6` | no |
| <a name="input_security_group_enable_ssh_access"></a> [security\_group\_enable\_ssh\_access](#input\_security\_group\_enable\_ssh\_access) | (Optional) Determines if SSH access (port 22) should be enabled in the security group.<br/><br/>When set to true, SSH access will be allowed from the CIDR ranges specified in<br/>`security_group_ingress_allow_access_from_cidr_range`. When false, only HTTPS<br/>access (port 443) will be allowed.<br/><br/>ex:<pre>security_group_enable_ssh_access = false</pre> | `bool` | `false` | no |
| <a name="input_security_group_ingress_allow_access_from_cidr_range"></a> [security\_group\_ingress\_allow\_access\_from\_cidr\_range](#input\_security\_group\_ingress\_allow\_access\_from\_cidr\_range) | (Optional) Comma delimited string of IPv4 CIDR range to allow access to anyscale resources.<br/>This should be the list of CIDR ranges that have access to the clusters. Public or private IPs are supported.<br/>This is added to the security group and allows port 443 (https) and 22 (ssh) access.<br/><br/>While not recommended, you can set this to `0.0.0.0/0` to allow access from anywhere.<br/><br/>Note: At least one of this variable or `security_group_ingress_with_existing_security_groups_map` must be provided.<br/><br/>ex:<pre>security_group_ingress_allow_access_from_cidr_range = "10.0.1.0/24,24.1.24.24/32"</pre> | `string` | `null` | no |
| <a name="input_security_group_ingress_with_existing_security_groups_map"></a> [security\_group\_ingress\_with\_existing\_security\_groups\_map](#input\_security\_group\_ingress\_with\_existing\_security\_groups\_map) | (Optional) List of security groups and rules to allow ingress from.<br/><br/>If this is provided, the security groups will be added to the ingress rules with the<br/>ports in the `rule` section.<br/><br/>Note: At least one of this variable or `security_group_ingress_allow_access_from_cidr_range` must be provided.<br/><br/>ex:<pre>security_group_ingress_with_existing_security_groups_map = [<br/>  {<br/>    rule              = "https-443-tcp"<br/>    security_group_id = "sg-0123456789001ab8e"<br/>  },<br/>  {<br/>    rule              = "ssh-tcp"<br/>    security_group_id = "sg-0123456789001ab8e"<br/>  }<br/>]</pre> | `list(map(string))` | `[]` | no |
| <a name="input_security_group_name"></a> [security\_group\_name](#input\_security\_group\_name) | (Optional) The name for the security group.<br/><br/>If left `null`, will default to `security_group_name_prefix` or `common_prefix`.<br/>If provided, overrides `security_group_name_prefix`.<br/><br/>ex:<pre>security_group_name = "anyscale-security-group"</pre> | `string` | `null` | no |
| <a name="input_security_group_name_prefix"></a> [security\_group\_name\_prefix](#input\_security\_group\_name\_prefix) | (Optional) The name prefix for the security group.<br/><br/>If `security_group_name` is provided, it will override this variable.<br/>The variable `common_prefix` is a fall-back prefix if this is not provided.<br/>Default is `null` but is set to `anyscale-security-group-` in a local variable.<br/><br/>ex:<pre>security_group_name_prefix = "anyscale-security-group-"</pre> | `string` | `null` | no |
| <a name="input_security_group_override_ingress_from_cidr_map"></a> [security\_group\_override\_ingress\_from\_cidr\_map](#input\_security\_group\_override\_ingress\_from\_cidr\_map) | (Optional) List of ingress rules to create with cidr ranges.<br/><br/>If this variable is provided/populated, the default rules will not be created. At a minimum, https needs<br/>to be allowed from a IPv4 CIDR block that allows access for the users who are using Anyscale.<br/><br/>ex:<pre>security_group_override_ingress_from_cidr_map = [<br/>  {<br/>    rule        = "https-443-tcp"<br/>    cidr_blocks = "10.100.10.10/32"<br/>  },<br/>  { rule = "nfs-tcp" },<br/>  {<br/>    rule        = "ssh-tcp"<br/>    cidr_blocks = "10.100.10.10/32"<br/>  },<br/>  {<br/>    from_port   = 10<br/>    to_port     = 20<br/>    protocol    = 6<br/>    description = "Service name is TEST"<br/>    cidr_blocks = "10.100.10.10/32"<br/>  }<br/>]</pre> | `list(map(string))` | `[]` | no |
| <a name="input_tags"></a> [tags](#input\_tags) | (Optional) A map of tags.<br/><br/>A map of default tags to be added to all resources that accept tags.<br/>Resource dependent tags will be appended to this list.<br/><br/>ex:<pre>tags = {<br/>  application = "Anyscale",<br/>  environment = "prod"<br/>}</pre> | `map(string)` | `{}` | no |
| <a name="input_use_common_name"></a> [use\_common\_name](#input\_use\_common\_name) | (Optional) Use a common name.<br/><br/>Determines if a standard name should be used across all resources.<br/>If set to true and `common_prefix` is also provided, the `common_prefix` will be used prefixed to a common name.<br/>If set to true and `common_prefix` is not provided, the prefix will be `anyscale-`<br/>If set to true, this will also use a random suffix to avoid name collisions.<br/><br/>ex:<pre>use_common_name = true</pre> | `bool` | `false` | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_anyscale_efs_arn"></a> [anyscale\_efs\_arn](#output\_anyscale\_efs\_arn) | Anyscale Elastic File System ARN. If an EFS resource was not created, return an empty string. |
| <a name="output_anyscale_efs_id"></a> [anyscale\_efs\_id](#output\_anyscale\_efs\_id) | Anyscale Elastic File System ID. If an EFS resource was not created, return an empty string. |
| <a name="output_anyscale_efs_mount_target_ids"></a> [anyscale\_efs\_mount\_target\_ids](#output\_anyscale\_efs\_mount\_target\_ids) | Anyscale Elastic File System mount target IDs. If EFS mount targets were not created, return an empty list. |
| <a name="output_anyscale_efs_mount_target_ips"></a> [anyscale\_efs\_mount\_target\_ips](#output\_anyscale\_efs\_mount\_target\_ips) | Anyscale Elastic File System mount target IPs. If EFS mount targets were not created, return an empty list. |
| <a name="output_anyscale_iam_instance_profile_role_arn"></a> [anyscale\_iam\_instance\_profile\_role\_arn](#output\_anyscale\_iam\_instance\_profile\_role\_arn) | Anyscale IAM instance profile role arn. |
| <a name="output_anyscale_iam_role_arn"></a> [anyscale\_iam\_role\_arn](#output\_anyscale\_iam\_role\_arn) | Anyscale IAM access role arn. |
| <a name="output_anyscale_iam_role_cluster_node_arn"></a> [anyscale\_iam\_role\_cluster\_node\_arn](#output\_anyscale\_iam\_role\_cluster\_node\_arn) | Anyscale IAM cluster node role arn. |
| <a name="output_anyscale_iam_role_external_id"></a> [anyscale\_iam\_role\_external\_id](#output\_anyscale\_iam\_role\_external\_id) | External ID of Anyscale IAM access role |
| <a name="output_anyscale_memorydb_cluster_arn"></a> [anyscale\_memorydb\_cluster\_arn](#output\_anyscale\_memorydb\_cluster\_arn) | Anyscale MemoryDB Cluster ARN. If a MemoryDB cluster was not created, return an empty string. |
| <a name="output_anyscale_memorydb_cluster_endpoint_address"></a> [anyscale\_memorydb\_cluster\_endpoint\_address](#output\_anyscale\_memorydb\_cluster\_endpoint\_address) | Anyscale MemoryDB Cluster Endpoint Address. If a MemoryDB cluster was not created, return an empty string. |
| <a name="output_anyscale_memorydb_cluster_endpoint_port"></a> [anyscale\_memorydb\_cluster\_endpoint\_port](#output\_anyscale\_memorydb\_cluster\_endpoint\_port) | Anyscale MemoryDB Cluster Endpoint Port. If a MemoryDB cluster was not created, return an empty string. |
| <a name="output_anyscale_memorydb_cluster_id"></a> [anyscale\_memorydb\_cluster\_id](#output\_anyscale\_memorydb\_cluster\_id) | Anyscale MemoryDB Cluster ID. If a MemoryDB cluster was not created, return an empty string. |
| <a name="output_anyscale_s3_bucket_id"></a> [anyscale\_s3\_bucket\_id](#output\_anyscale\_s3\_bucket\_id) | Anyscale S3 Bucket ID. If a bucket was not created, return an empty string. |
| <a name="output_anyscale_security_group_id"></a> [anyscale\_security\_group\_id](#output\_anyscale\_security\_group\_id) | Anyscale Security Group ID. If a security group was not created, return an empty string. |
| <a name="output_anyscale_vpc_id"></a> [anyscale\_vpc\_id](#output\_anyscale\_vpc\_id) | Anyscale VPC ID. If there was not one created, return the one that was used during other resource creation. |
| <a name="output_anyscale_vpc_private_routetable_ids"></a> [anyscale\_vpc\_private\_routetable\_ids](#output\_anyscale\_vpc\_private\_routetable\_ids) | Anyscale VPC Private Route Table IDs. If none were created, return an empty list. |
| <a name="output_anyscale_vpc_private_subnet_ids"></a> [anyscale\_vpc\_private\_subnet\_ids](#output\_anyscale\_vpc\_private\_subnet\_ids) | Anyscale VPC Private Subnet IDs. If there were none created, return an empty list. |
| <a name="output_anyscale_vpc_private_subnet_ids_az_map"></a> [anyscale\_vpc\_private\_subnet\_ids\_az\_map](#output\_anyscale\_vpc\_private\_subnet\_ids\_az\_map) | Anyscale VPC Private Subnet IDs to AZ Map. If there were none created, return an empty map. |
| <a name="output_anyscale_vpc_public_routetable_ids"></a> [anyscale\_vpc\_public\_routetable\_ids](#output\_anyscale\_vpc\_public\_routetable\_ids) | Anyscale VPC Public Route Table IDs. If none were created, return an empty list. |
| <a name="output_anyscale_vpc_public_subnet_ids"></a> [anyscale\_vpc\_public\_subnet\_ids](#output\_anyscale\_vpc\_public\_subnet\_ids) | Anyscale VPC Public Subnet IDs. If there were none created, return an empty list. |
| <a name="output_anyscale_vpc_public_subnet_ids_az_map"></a> [anyscale\_vpc\_public\_subnet\_ids\_az\_map](#output\_anyscale\_vpc\_public\_subnet\_ids\_az\_map) | Anyscale VPC Public Subnet IDs to AZ Map. If there were none created, return an empty map. |
<!-- END_TF_DOCS -->

<!-- References -->
[Terraform]: https://www.terraform.io
[Anyscale]: https://www.anyscale.com
[Issues]: https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/issues
