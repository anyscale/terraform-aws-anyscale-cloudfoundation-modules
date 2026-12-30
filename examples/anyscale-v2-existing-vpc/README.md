# Anyscale v2 Stack with an Existing VPC

This example creates the AWS resources for an Anyscale Cloud in a VPC you already have, and registers the cloud in the
same apply. A second apply finishes the setup.

What sets this example apart:

- It doesn't create a VPC, subnets or an S3 gateway endpoint.
- The subnets must be in the VPC you name, or the plan fails. They must reach the internet, directly or through a NAT
  gateway, or the clusters can't start.
- It creates an EFS file system with one mount target per availability zone of your subnets.
- Only the addresses you choose can reach the clusters.

## Before you start

You need:

- Terraform or OpenTofu 1.9.0 or later. With OpenTofu, run `tofu` instead of `terraform`.
- AWS credentials for the cloud's account, from environment variables, a shared profile or SSO.
- An Anyscale token. Install the Anyscale CLI and run `anyscale login`, or export `ANYSCALE_CLI_TOKEN`. Never put the
  token in a `.tf` or `.tfvars` file.

## Create the cloud

**Before the first apply, make sure that no cloud with this name, or on these AWS resources, already exists.** If one
does, set `anyscale_cloud_id` first and follow [the import steps](#if-you-already-registered-this-cloud-with-the-cli).
Otherwise the apply can take the cloud over and change its settings, or register the same resources as a second cloud.
**The plan won't tell you:** it shows a create in both cases.

1. In a checkout of this repository, change to `examples/anyscale-v2-existing-vpc` and create a `terraform.tfvars`
   file:

   ```hcl
   aws_region                   = "us-east-2"
   anyscale_cloud_name          = "my-anyscale-cloud"
   anyscale_external_id         = "my-cloud-external-id"
   customer_ingress_cidr_ranges = "203.0.113.10/32"
   existing_vpc_id              = "vpc-1234567890"
   existing_subnet_ids          = ["subnet-1234567890", "subnet-0987654321"]
   s3_tag_value                 = "my-example-tag-value"
   ```

   - `anyscale_cloud_name`: a name that no other cloud in your Anyscale organization uses. It can't be changed later.
   - `anyscale_external_id`: a string you choose, also unique in your organization. Enter only your own part: the
     example adds your organization ID and a dash in front.
   - `existing_vpc_id` and `existing_subnet_ids`: the VPC and subnets to use.
   - `customer_ingress_cidr_ranges`: the addresses that need to reach your clusters.
   - `s3_tag_value`: any value. It only shows how to tag the bucket.

2. Review the plan:

   ```sh
   terraform init
   terraform plan
   ```

   It should add the AWS resources and one `anyscale_cloud`.

3. Apply, then read the cloud's ID:

   ```sh
   terraform apply
   terraform output -raw anyscale_cloud_id
   ```

## Finish the setup

Add the ID to `terraform.tfvars`, then run `terraform apply` again:

```hcl
anyscale_cloud_id = "cld_1234567890abcdef"
```

The plan should show only in-place changes and nothing to destroy. It tags the AWS resources with the cloud's ID and
adds tag conditions to selected control plane permissions.

## If you already registered this cloud with the CLI

Terraform can import the cloud instead of creating a new one. Start from the Terraform state that already manages
these AWS resources.

1. Add the cloud's name and ID to `terraform.tfvars`:

   ```hcl
   anyscale_cloud_name = "my-existing-cloud"
   anyscale_cloud_id   = "cld_1234567890abcdef"
   ```

   - Leave `anyscale_external_id` exactly as it is, even if it already includes your organization ID. A different
     value replaces the cloud. If you no longer have it, take the cloud's external ID and remove the first
     `<organization ID>-`.
   - If the cloud was registered without an external ID, leave `anyscale_external_id` unset.

2. Review the plan:

   ```sh
   terraform init -upgrade
   terraform plan
   ```

   It should say `1 to import` and `0 to destroy`.

   - If it would create the roles, bucket or security group, or add a cloud, stop. Check the workspace, state and
     inputs.
   - If it would replace the cloud, stop. Make the configuration match the existing cloud.
   - If it changes a setting you want to keep, such as `auto_add_user`, add that setting to `cloud.tf`.

3. Run `terraform apply`.

To keep using the CLI instead, stay on your current release of this module, or follow the
[`anyscale-v2`](../anyscale-v2/) example.

## Delete the cloud

`terraform destroy` deletes the Anyscale Cloud, imported or not, as well as the AWS resources. This can't be undone.

1. Stop workloads that write to the bucket, and back up anything you need. Empty the bucket, including all object
   versions and delete markers. Otherwise its deletion can fail after the cloud is gone.
2. Terminate running clusters. They block the deletion.
3. Run `terraform destroy`, without `-auto-approve`. **Before you confirm, check that the plan destroys
   `anyscale_cloud.this` with your cloud's ID.**

   - If the ID is wrong, answer `no`.
   - If the cloud is missing, answer `no`, unless someone who can see all clouds in the right organization has
     confirmed in the Anyscale console that it is already deleted. Your token may have lost access or belong to
     another organization, and Terraform doesn't always warn you.

   Going on without this check can delete the security group and IAM roles that a live cloud still uses.
4. After the cloud is deleted, remove `anyscale_cloud_id` from `terraform.tfvars`. Otherwise the next plan or apply
   fails with `Cannot import non-existent remote object`.

<!-- BEGIN_TF_DOCS -->
## Requirements

| Name | Version |
| ---- | ------- |
| <a name="requirement_terraform"></a> [terraform](#requirement\_terraform) | >= 1.9 |
| <a name="requirement_anyscale"></a> [anyscale](#requirement\_anyscale) | >= 0.52.0 |
| <a name="requirement_aws"></a> [aws](#requirement\_aws) | >= 5.0, < 7.0 |

## Providers

| Name | Version |
| ---- | ------- |
| <a name="provider_anyscale"></a> [anyscale](#provider\_anyscale) | >= 0.52.0 |
| <a name="provider_aws"></a> [aws](#provider\_aws) | >= 5.0, < 7.0 |

## Modules

| Name | Source | Version |
| ---- | ------ | ------- |
| <a name="module_aws_anyscale_v2_existing_vpc"></a> [aws\_anyscale\_v2\_existing\_vpc](#module\_aws\_anyscale\_v2\_existing\_vpc) | ../../ | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [anyscale_cloud.this](https://registry.terraform.io/providers/anyscale/anyscale/latest/docs/resources/cloud) | resource |
| [anyscale_clouds.existing](https://registry.terraform.io/providers/anyscale/anyscale/latest/docs/data-sources/clouds) | data source |
| [anyscale_organization.current](https://registry.terraform.io/providers/anyscale/anyscale/latest/docs/data-sources/organization) | data source |
| [aws_subnet.existing](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/subnet) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_anyscale_cloud_name"></a> [anyscale\_cloud\_name](#input\_anyscale\_cloud\_name) | (Required) The name of the Anyscale Cloud to register. It can't be changed later.<br/><br/>If you already registered these resources with the Anyscale CLI, use that cloud's name and also set<br/>`anyscale_cloud_id`. Otherwise Terraform takes over the cloud, or registers a second one if the name is different.<br/><br/>ex:<pre>anyscale_cloud_name = "my-anyscale-cloud"</pre> | `string` | n/a | yes |
| <a name="input_aws_region"></a> [aws\_region](#input\_aws\_region) | The AWS region in which all resources will be created. | `string` | n/a | yes |
| <a name="input_customer_ingress_cidr_ranges"></a> [customer\_ingress\_cidr\_ranges](#input\_customer\_ingress\_cidr\_ranges) | The IPv4 CIDR block that is allowed to access the clusters.<br/>This provides the ability to lock down the v1 stack to just the public IPs of a corporate network.<br/>This is added to the security group and allows port 443 (https) and 22 (ssh) access.<br/>ex: `52.1.1.23/32,10.1.0.0/16'<br/>` | `string` | n/a | yes |
| <a name="input_existing_subnet_ids"></a> [existing\_subnet\_ids](#input\_existing\_subnet\_ids) | (Required) Existing Subnet IDs.<br/>The IDs of existing subnets to use. This should not be the entire ARN of the subnet, just the ID.<br/>These subnets should be in the `existing_vpc_id`.<br/>ex:<pre>existing_subnet_ids = ["subnet-1234567890", "subnet-0987654321"]</pre> | `list(string)` | n/a | yes |
| <a name="input_existing_vpc_id"></a> [existing\_vpc\_id](#input\_existing\_vpc\_id) | (Required) Existing VPC ID.<br/>The ID of an existing VPC to use. This should not be the entire ARN of the VPC, just the ID.<br/>ex:<pre>existing_vpc_id = "vpc-1234567890"</pre> | `string` | n/a | yes |
| <a name="input_s3_tag_value"></a> [s3\_tag\_value](#input\_s3\_tag\_value) | This is used to set the S3 tag value for testing purposes | `string` | n/a | yes |
| <a name="input_anyscale_cloud_id"></a> [anyscale\_cloud\_id](#input\_anyscale\_cloud\_id) | (Optional) The ID of the Anyscale Cloud, once it exists.<br/><br/>Set this in two cases:<br/>  - After the first apply, to the `anyscale_cloud_id` output. Applying again tags the resources with the cloud ID and<br/>    limits the control plane role to instances that carry that tag.<br/>  - Before the first apply, if the cloud is already registered. Terraform then imports the cloud instead of creating one.<br/><br/>ex:<pre>anyscale_cloud_id = "cld_abcdefghijklmnop1234567890"</pre> | `string` | `null` | no |
| <a name="input_anyscale_deploy_env"></a> [anyscale\_deploy\_env](#input\_anyscale\_deploy\_env) | (Optional) Anyscale deploy environment. Used in resource names and tags. | `string` | `"production"` | no |
| <a name="input_anyscale_external_id"></a> [anyscale\_external\_id](#input\_anyscale\_external\_id) | (Optional) A string that will be used for the IAM trust policy.<br/>The trust policy for the control plane IAM role will be locked down to the provided external ID.<br/><br/>Required for a new cloud. Leave it unset for a cloud that you registered without an external ID, and set<br/>`anyscale_cloud_id` instead.<br/><br/>Your Anyscale organization ID is added to the front, so don't include it here.<br/>Changing this after the cloud exists replaces the cloud.<br/><br/>ex:<pre>anyscale_external_id = "external-id-12345"</pre> | `string` | `null` | no |
| <a name="input_tags"></a> [tags](#input\_tags) | (Optional) A map of tags to all resources that accept tags. | `map(string)` | <pre>{<br/>  "environment": "test",<br/>  "test": true<br/>}</pre> | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_anyscale_cloud_id"></a> [anyscale\_cloud\_id](#output\_anyscale\_cloud\_id) | The ID of the registered Anyscale Cloud. After the first apply, set the anyscale\_cloud\_id variable to this value and apply again. |
| <a name="output_anyscale_cloud_name"></a> [anyscale\_cloud\_name](#output\_anyscale\_cloud\_name) | The name of the registered Anyscale Cloud. |
| <a name="output_anyscale_v2_efs_id"></a> [anyscale\_v2\_efs\_id](#output\_anyscale\_v2\_efs\_id) | Anyscale Elastic File System ID. |
| <a name="output_anyscale_v2_iam_instance_role_arn"></a> [anyscale\_v2\_iam\_instance\_role\_arn](#output\_anyscale\_v2\_iam\_instance\_role\_arn) | Anyscale IAM instance role arn. |
| <a name="output_anyscale_v2_iam_role_arn"></a> [anyscale\_v2\_iam\_role\_arn](#output\_anyscale\_v2\_iam\_role\_arn) | Anyscale IAM access role arn. |
| <a name="output_anyscale_v2_s3_bucket_id"></a> [anyscale\_v2\_s3\_bucket\_id](#output\_anyscale\_v2\_s3\_bucket\_id) | Anyscale S3 Bucket ID. If a bucket was not created, return an empty string. |
| <a name="output_anyscale_v2_security_group_id"></a> [anyscale\_v2\_security\_group\_id](#output\_anyscale\_v2\_security\_group\_id) | Anyscale Security Group ID. If a security group was not created, return an empty string. |
<!-- END_TF_DOCS -->

<!-- References -->
[Terraform]: https://www.terraform.io
[Anyscale]: https://www.anyscale.com
[Issues]: https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/issues
[badge-release]: https://img.shields.io/github/v/release/anyscale/terraform-aws-anyscale-cloudfoundation-modules.svg?style=for-the-badge&labelColor=0066FF&color=CCE0FF
[badge-build]: https://img.shields.io/github/actions/workflow/status/anyscale/terraform-aws-anyscale-cloudfoundation-modules/main.yml?style=for-the-badge
[badge-terraform]: https://img.shields.io/badge/terraform-1.9.x+%20-623CE4.svg?logo=terraform&style=for-the-badge&labelColor=DDDDDD
[badge-tf-aws]: https://img.shields.io/badge/AWS-5.+_or_6.+-F8991D.svg?logo=terraform&style=for-the-badge&labelColor=DDDDDD
[badge-anyscale-cli]: https://img.shields.io/badge/anyscale%20cli-0.26.125+-0066FF.svg?style=for-the-badge&labelColor=CCE0FF&logo=data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAzIiBoZWlnaHQ9IjIwMyIgdmlld0JveD0iMCAwIDIwMyAyMDMiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xNDMuNzg5IDEwNC42NzVMMTE2LjMyMyAxNTIuMjUySDE3MS42MzVDMTczLjY2NiAxNTIuMjUyIDE3NS41NDUgMTUxLjE3IDE3Ni41NyAxNDkuNDA1TDIwMi4zOTUgMTA0LjY3NUgxNDMuNzg5WiIgZmlsbD0iIzAwNjZGRiIvPgo8cGF0aCBkPSJNMjAyLjM5NSA5OC4zMjUzTDE3Ni41NyA1My41OTQ5QzE3NS41NTUgNTEuODI5NiAxNzMuNjc2IDUwLjc0NzYgMTcxLjYzNSA1MC43NDc2SDExNi4zMjNMMTQzLjc4OSA5OC4zMjUzSDIwMi4zOTVaIiBmaWxsPSIjMDA2NkZGIi8+CjxwYXRoIGQ9Ik02MS4zODk0IDUwLjc0NzZIMTE2LjMyMkw4OC42NjYxIDIuODQ3MjZDODcuNjUwNiAxLjA4MTk2IDg1Ljc3MTQgMCA4My43MzA5IDBIMzIuMDgxNkw2MS4zNzk5IDUwLjc0NzZINjEuMzg5NFoiIGZpbGw9IiMwMDY2RkYiLz4KPHBhdGggZD0iTTI2LjU4NjQgMy4xNjk5NUwwLjc2MTc2NCA0Ny45MDA0Qy0wLjI1Mzc1OCA0OS42NjU3IC0wLjI1Mzc1OCA1MS44Mjk2IDAuNzYxNzY0IDUzLjU5NDlMMjguNDE4MSAxMDEuNDk1TDU1Ljg4NDcgNTMuOTE3NkwyNi41ODY0IDMuMTY5OTVaIiBmaWxsPSIjMDA2NkZGIi8+CjxwYXRoIGQ9Ik01NS44OTQyIDE0OS4wNzNMMjguNDI3NiAxMDEuNDk1TDAuNzYxNzY0IDE0OS40MDVDLTAuMjUzNzU4IDE1MS4xNyAtMC4yNTM3NTggMTUzLjMzNCAwLjc2MTc2NCAxNTUuMUwyNi41ODY0IDE5OS44M0w1NS44ODQ3IDE0OS4wODJMNTUuODk0MiAxNDkuMDczWiIgZmlsbD0iIzAwNjZGRiIvPgo8cGF0aCBkPSJNMzIuMDgxNiAyMDNIODMuNzMwOUM4NS43NjE5IDIwMyA4Ny42NDExIDIwMS45MTggODguNjY2MSAyMDAuMTUzTDExNi4zMjIgMTUyLjI1Mkg2MS4zODk0TDMyLjA5MTEgMjAzSDMyLjA4MTZaIiBmaWxsPSIjMDA2NkZGIi8+Cjwvc3ZnPg==
[build-status]: https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/actions
