<!-- The Terraform Registry puts every image on its own line unless it has this inline style. -->
<p>
  <a href="https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/actions"><img style="display:inline" alt="Build Status" src="https://img.shields.io/github/actions/workflow/status/anyscale/terraform-aws-anyscale-cloudfoundation-modules/main.yml?style=for-the-badge"></a>
  <a href="https://github.com/hashicorp/terraform/releases"><img style="display:inline" alt="Terraform Version" src="https://img.shields.io/badge/terraform-1.9.x+%20-623CE4.svg?logo=terraform&amp;style=for-the-badge&amp;labelColor=DDDDDD"></a>
  <a href="https://github.com/terraform-providers/terraform-provider-aws/releases"><img style="display:inline" alt="AWS Provider Version" src="https://img.shields.io/badge/AWS-5.+_or_6.+-F8991D.svg?logo=terraform&amp;style=for-the-badge&amp;labelColor=DDDDDD"></a>
  <a href="https://docs.anyscale.com/reference/quickstart-cli"><img style="display:inline" alt="Anyscale CLI" src="https://img.shields.io/badge/anyscale%20cli-0.26.125+-0066FF.svg?style=for-the-badge&amp;labelColor=CCE0FF&amp;logo=data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAzIiBoZWlnaHQ9IjIwMyIgdmlld0JveD0iMCAwIDIwMyAyMDMiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xNDMuNzg5IDEwNC42NzVMMTE2LjMyMyAxNTIuMjUySDE3MS42MzVDMTczLjY2NiAxNTIuMjUyIDE3NS41NDUgMTUxLjE3IDE3Ni41NyAxNDkuNDA1TDIwMi4zOTUgMTA0LjY3NUgxNDMuNzg5WiIgZmlsbD0iIzAwNjZGRiIvPgo8cGF0aCBkPSJNMjAyLjM5NSA5OC4zMjUzTDE3Ni41NyA1My41OTQ5QzE3NS41NTUgNTEuODI5NiAxNzMuNjc2IDUwLjc0NzYgMTcxLjYzNSA1MC43NDc2SDExNi4zMjNMMTQzLjc4OSA5OC4zMjUzSDIwMi4zOTVaIiBmaWxsPSIjMDA2NkZGIi8+CjxwYXRoIGQ9Ik02MS4zODk0IDUwLjc0NzZIMTE2LjMyMkw4OC42NjYxIDIuODQ3MjZDODcuNjUwNiAxLjA4MTk2IDg1Ljc3MTQgMCA4My43MzA5IDBIMzIuMDgxNkw2MS4zNzk5IDUwLjc0NzZINjEuMzg5NFoiIGZpbGw9IiMwMDY2RkYiLz4KPHBhdGggZD0iTTI2LjU4NjQgMy4xNjk5NUwwLjc2MTc2NCA0Ny45MDA0Qy0wLjI1Mzc1OCA0OS42NjU3IC0wLjI1Mzc1OCA1MS44Mjk2IDAuNzYxNzY0IDUzLjU5NDlMMjguNDE4MSAxMDEuNDk1TDU1Ljg4NDcgNTMuOTE3NkwyNi41ODY0IDMuMTY5OTVaIiBmaWxsPSIjMDA2NkZGIi8+CjxwYXRoIGQ9Ik01NS44OTQyIDE0OS4wNzNMMjguNDI3NiAxMDEuNDk1TDAuNzYxNzY0IDE0OS40MDVDLTAuMjUzNzU4IDE1MS4xNyAtMC4yNTM3NTggMTUzLjMzNCAwLjc2MTc2NCAxNTUuMUwyNi41ODY0IDE5OS44M0w1NS44ODQ3IDE0OS4wODJMNTUuODk0MiAxNDkuMDczWiIgZmlsbD0iIzAwNjZGRiIvPgo8cGF0aCBkPSJNMzIuMDgxNiAyMDNIODMuNzMwOUM4NS43NjE5IDIwMyA4Ny42NDExIDIwMS45MTggODguNjY2MSAyMDAuMTUzTDExNi4zMjIgMTUyLjI1Mkg2MS4zODk0TDMyLjA5MTEgMjAzSDMyLjA4MTZaIiBmaWxsPSIjMDA2NkZGIi8+Cjwvc3ZnPg=="></a>
</p>

# Anyscale v2 Stack with Private Subnets

This example creates AWS resources and registers a private Anyscale Cloud in the same apply. Clusters run in
private subnets. A second apply tags the resources with the cloud ID and narrows the control plane role.

This example builds:
- An Anyscale Cloud that uses the resources below, registered as a private cloud
- A VPC with public subnets that hold NAT gateways, and private subnets for the clusters
- Security groups that allow access to the clusters only from inside the VPC
- IAM roles for the control plane and the data plane, plus a policy that reads the MemoryDB cluster's details
- An S3 bucket and its bucket policy
- An EFS file system
- A MemoryDB cluster for Anyscale Services head node high availability

Provide a private route to the clusters. The ingress rule in `main.tf` allows `172.24.0.0/16`. If a VPN or Transit
Gateway preserves a source address outside that range, include the required client CIDRs in
`security_group_ingress_allow_access_from_cidr_range`.

## Before you start

You need:

- Terraform 1.9.0 or later, or OpenTofu 1.9.0 or later. The commands below use `terraform`; `tofu` works the same.
- AWS credentials for the account the cloud runs in, in a form the AWS provider reads: environment variables, a
  shared profile, or SSO.
- An Anyscale token. Install the Anyscale CLI and run `anyscale login`, which writes the token file the provider
  reads, or export `ANYSCALE_CLI_TOKEN`. Don't put the token in a `.tf` or `.tfvars` file.

## Create the cloud

These steps are for a new cloud with new AWS resources. If these AWS resources are already registered
as a cloud, skip to [If you already registered this cloud with the CLI](#if-you-already-registered-this-cloud-with-the-cli).

Run these commands from the `examples/anyscale-v2-privatesubnets/` folder in a checkout of this repository.
Choose a cloud name and an external ID that no other cloud in your Anyscale organization uses.

1. Create a `terraform.tfvars` file:

   ```hcl
   aws_region           = "us-east-2"
   anyscale_cloud_name  = "my-anyscale-cloud"
   anyscale_external_id = "my-cloud-external-id"
   ```

   `anyscale_cloud_name` is the cloud's name, and it can't be changed later. `anyscale_external_id` is a string of
   your choosing: this example puts your Anyscale organization ID and a dash in front of it and locks the control
   plane role's trust policy to the result.

2. Download the providers:

   ```sh
   terraform init
   ```

3. Review the plan:

   ```sh
   terraform plan
   ```

   A new stack should show the AWS resources and one `anyscale_cloud` to add. If the plan warns about an existing
   name or external ID, stop and check which resources the cloud uses. For a separate stack, choose a unique name
   and external ID. The warning does not block apply. Applying can take over a same-name cloud and disable automatic
   user access, lineage tracking and aggregated logs, or register the same resources twice under different names.

4. Apply:

   ```sh
   terraform apply
   ```

   If registration reports access denied for `memorydb:DescribeClusters`, check that the control plane role's inline
   policy names the correct cluster ARN. Allow time for IAM changes to propagate, then run `terraform plan`. The
   cloud may already exist even though registration failed. Check the cloud and Terraform state before retrying.
   Stop if the plan would replace a cloud you need to keep or add a cloud that already exists.

   After a successful apply, read the cloud's ID:

   ```sh
   terraform output -raw anyscale_cloud_id
   ```

## Finish the setup

Until you set the cloud's ID, every plan warns that a cloud with this name or external ID already exists. That is
expected at this point: the warning is about the cloud you just created, and it stops once the ID is set.

Set the cloud's ID in `terraform.tfvars`:

```hcl
anyscale_cloud_id = "cld_1234567890abcdef"
```

Then apply again:

```sh
terraform apply
```

These are in-place changes. They add the `anyscale-cloud-id` tag to the AWS resources, and tag conditions to
selected control plane permissions, including those to manage EC2 instances, load balancers, certificates and
CloudFormation stacks. The plan should show nothing to destroy.

## If you already registered this cloud with the CLI

Start from the Terraform state that manages these AWS resources. If the plan would create the VPC, roles or
bucket, or add a cloud, stop and check the workspace, state and inputs. If these AWS resources are already
registered as an Anyscale Cloud, for example with the Anyscale CLI, Terraform can import that cloud instead
of creating a new one.

1. Add the existing cloud's name and ID to `terraform.tfvars`:

   ```hcl
   anyscale_cloud_name = "my-existing-cloud"
   anyscale_cloud_id   = "cld_1234567890abcdef"
   ```

   If your inputs still set `anyscale_org_id`, remove it: that value now comes from the token.

   Leave `anyscale_external_id` as it is, even if your value already includes your organization ID. A different value
   replaces the cloud. If you no longer have the value, take the cloud's external ID and remove the first
   `<organization ID>-` from it.

2. Run:

   ```sh
   terraform init -upgrade
   terraform plan
   ```

3. Read the plan. It should say `1 to import` and `0 to destroy`. If it says the cloud must be replaced, stop and
   make the configuration match the existing cloud. If it changes a setting you want to keep, such as
   `auto_add_user`, add that setting to `cloud.tf`.

4. Apply:

   ```sh
   terraform apply
   ```

To keep registering clouds with the CLI instead, stay on the release of this module that you already use, or follow
the [`anyscale-v2`](../anyscale-v2/) example, which still registers clouds with the CLI.

## Delete the cloud

`terraform destroy` deletes the Anyscale Cloud as well as the AWS resources. This can't be undone.

**Before you confirm, check that the plan shows `anyscale_cloud.this` with your cloud's ID marked for destruction.**
If the ID is wrong, answer `no`. If the cloud is missing, answer `no` unless you've independently confirmed that an
earlier destroy deleted it. To verify deletion, check the Anyscale console with an account that can see all clouds in
the correct organization. The token may have lost access or belong to another organization, and Terraform doesn't
always warn you. Going on would delete the network and IAM roles that the cloud still uses. Don't use `-auto-approve`.

- Before destroying, stop workloads that write to the bucket and back up anything you need. Empty the bucket,
  including all object versions and delete markers. Otherwise bucket deletion can fail after the cloud is gone. If
  you rely on `anyscale_s3_force_destroy = true`, apply that setting before destroy.
- The resources are deleted in a safe order. The control plane role and its policies live until the cloud is gone,
  because the provider uses that role to remove the cloud's load balancers.
- Cloud deletion has a 30-minute default timeout, including load balancer removal. Once the cloud reaches
  `DELETING`, deletion cannot be undone. If teardown reports running clusters, terminate them and retry
  `terraform destroy`.
- Destroy also deletes an imported cloud. To keep the cloud, don't destroy its AWS resources.
- After the cloud is deleted, remove `anyscale_cloud_id` from `terraform.tfvars` before you plan or apply this
  configuration again. Otherwise Terraform fails with `Cannot import non-existent remote object`. `terraform destroy`
  still works with the ID set.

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
| <a name="module_aws_anyscale_v2_private_vpc"></a> [aws\_anyscale\_v2\_private\_vpc](#module\_aws\_anyscale\_v2\_private\_vpc) | ../../ | n/a |

## Resources

| Name | Type |
| ---- | ---- |
| [anyscale_cloud.this](https://registry.terraform.io/providers/anyscale/anyscale/latest/docs/resources/cloud) | resource |
| [aws_iam_role_policy.memorydb_describe](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/iam_role_policy) | resource |
| [anyscale_clouds.existing](https://registry.terraform.io/providers/anyscale/anyscale/latest/docs/data-sources/clouds) | data source |
| [anyscale_organization.current](https://registry.terraform.io/providers/anyscale/anyscale/latest/docs/data-sources/organization) | data source |

## Inputs

| Name | Description | Type | Default | Required |
| ---- | ----------- | ---- | ------- | :------: |
| <a name="input_anyscale_cloud_name"></a> [anyscale\_cloud\_name](#input\_anyscale\_cloud\_name) | (Required) The name of the Anyscale Cloud to register. It can't be changed later.<br/><br/>If you already registered these resources with the Anyscale CLI, use that cloud's name and also set<br/>`anyscale_cloud_id`. Otherwise Terraform takes over the cloud, or registers a second one if the name is different.<br/><br/>ex:<pre>anyscale_cloud_name = "my-anyscale-cloud"</pre> | `string` | n/a | yes |
| <a name="input_anyscale_external_id"></a> [anyscale\_external\_id](#input\_anyscale\_external\_id) | (Required) A string that will be used for the IAM trust policy.<br/>The trust policy for the control plane IAM role will be locked down to the provided external ID.<br/><br/>Your Anyscale organization ID is added to the front, so don't include it here.<br/>Changing this after the cloud exists replaces the cloud.<br/><br/>ex:<pre>anyscale_external_id = "external-id-12345"</pre> | `string` | n/a | yes |
| <a name="input_aws_region"></a> [aws\_region](#input\_aws\_region) | (Required) The AWS region in which all resources will be created.<br/>ex:<pre>aws_region = "us-east-2"</pre> | `string` | n/a | yes |
| <a name="input_anyscale_cloud_id"></a> [anyscale\_cloud\_id](#input\_anyscale\_cloud\_id) | (Optional) The ID of the Anyscale Cloud, once it exists.<br/><br/>Set this in two cases:<br/>  - After the first apply, to the `anyscale_cloud_id` output. Applying again tags the resources with the cloud ID and<br/>    limits the control plane role to instances that carry that tag.<br/>  - Before the first apply, if the cloud is already registered. Terraform then imports the cloud instead of creating one.<br/><br/>ex:<pre>anyscale_cloud_id = "cld_abcdefghijklmnop1234567890"</pre> | `string` | `null` | no |
| <a name="input_anyscale_s3_force_destroy"></a> [anyscale\_s3\_force\_destroy](#input\_anyscale\_s3\_force\_destroy) | This is used to set the S3 force destroy value for testing purposes | `bool` | `false` | no |
| <a name="input_s3_tag_value"></a> [s3\_tag\_value](#input\_s3\_tag\_value) | This is used to set the S3 tag value for testing purposes | `string` | `"testing"` | no |
| <a name="input_tags"></a> [tags](#input\_tags) | (Optional) A map of tags.<br/>These tags will be added to all cloud resources that accept tags.<br/>ex:<pre>tags = {<br/>  "environment" = "test",<br/>  "team" = "anyscale"<br/>}</pre> | `map(string)` | <pre>{<br/>  "environment": "test",<br/>  "test": true<br/>}</pre> | no |

## Outputs

| Name | Description |
| ---- | ----------- |
| <a name="output_anyscale_cloud_id"></a> [anyscale\_cloud\_id](#output\_anyscale\_cloud\_id) | The ID of the registered Anyscale Cloud. After the first apply, set the anyscale\_cloud\_id variable to this value and apply again. |
| <a name="output_anyscale_cloud_name"></a> [anyscale\_cloud\_name](#output\_anyscale\_cloud\_name) | The name of the registered Anyscale Cloud. |
| <a name="output_anyscale_v2_efs_id"></a> [anyscale\_v2\_efs\_id](#output\_anyscale\_v2\_efs\_id) | Anyscale Elastic File System ID. |
| <a name="output_anyscale_v2_iam_instance_role_arn"></a> [anyscale\_v2\_iam\_instance\_role\_arn](#output\_anyscale\_v2\_iam\_instance\_role\_arn) | Anyscale IAM instance role arn. |
| <a name="output_anyscale_v2_iam_role_arn"></a> [anyscale\_v2\_iam\_role\_arn](#output\_anyscale\_v2\_iam\_role\_arn) | Anyscale IAM access role arn. |
| <a name="output_anyscale_v2_private_subnet_ids"></a> [anyscale\_v2\_private\_subnet\_ids](#output\_anyscale\_v2\_private\_subnet\_ids) | Anyscale VPC Private Subnet IDs. If there were none created, return an empty string. |
| <a name="output_anyscale_v2_public_subnet_ids"></a> [anyscale\_v2\_public\_subnet\_ids](#output\_anyscale\_v2\_public\_subnet\_ids) | Anyscale VPC Public Subnet IDs. If there were none created, return an empty string. |
| <a name="output_anyscale_v2_s3_bucket_id"></a> [anyscale\_v2\_s3\_bucket\_id](#output\_anyscale\_v2\_s3\_bucket\_id) | Anyscale S3 Bucket ID. If a bucket was not created, return an empty string. |
| <a name="output_anyscale_v2_security_group_id"></a> [anyscale\_v2\_security\_group\_id](#output\_anyscale\_v2\_security\_group\_id) | Anyscale Security Group ID. If a security group was not created, return an empty string. |
| <a name="output_anyscale_v2_vpc_id"></a> [anyscale\_v2\_vpc\_id](#output\_anyscale\_v2\_vpc\_id) | Anyscale VPC ID. If there was not one created, return the one that was used during other resource creation. |
| <a name="output_memorydb_address_for_anyscaleservices"></a> [memorydb\_address\_for\_anyscaleservices](#output\_memorydb\_address\_for\_anyscaleservices) | Anyscale MemoryDB Cluster Address. |
<!-- END_TF_DOCS -->

<!-- References -->
[Terraform]: https://www.terraform.io
[Anyscale]: https://www.anyscale.com
[Issues]: https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/issues
