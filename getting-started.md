# Getting Started: An Anyscale Cloud on AWS

In this guide you build the AWS resources that an Anyscale Cloud runs on, all sharing a common name prefix, and register
the cloud with the [Anyscale Terraform provider](https://registry.terraform.io/providers/anyscale/anyscale/latest) in the
same `terraform apply`, from your laptop. It uses the [anyscale-v2-commonname](examples/anyscale-v2-commonname) example,
which calls this repository's root module.

The example builds:

- An Anyscale Cloud that uses the resources below
- A VPC with an internet gateway, route tables, and publicly routed subnets (no private subnets)
- Security groups that allow access to the clusters from the addresses you choose
- IAM roles for the control plane and the data plane. The cluster role includes CloudWatch Logs and metrics permissions, AmazonS3ReadOnlyAccess, AmazonSQSReadOnlyAccess, and DynamoDB List and Describe permissions across resources
- An S3 bucket and bucket policy

This example omits private subnets, EFS and MemoryDB. See [anyscale-v2-privatesubnets](examples/anyscale-v2-privatesubnets)
for private networking.

## Before you start

You need:

1. An AWS account, and a user or role that can create the VPC, S3 and security group resources above, and the IAM roles, policies and instance profiles. PowerUserAccess alone lacks `iam:CreateRole` and `iam:CreatePolicy`. If a service account runs Terraform, give that identity the same permissions.
2. Terraform 1.9.0 or later, or OpenTofu 1.9.0 or later. With OpenTofu, use `tofu` wherever this guide uses `terraform`.
   - On a Mac with `brew`: `brew install hashicorp/tap/terraform`
   - Other [Terraform](https://developer.hashicorp.com/terraform/tutorials/gcp-get-started/install-cli) or [OpenTofu](https://opentofu.org/docs/intro/install/) install options
3. The AWS CLI, signed in with your organization's credentials: `brew install awscli`, or the [other install options](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html). For IAM Identity Center, run `aws configure sso` once, then `export AWS_PROFILE=your-profile` and `aws sso login`. Run `aws sts get-caller-identity` and check the account and role.
4. The Anyscale CLI, signed in to your Anyscale organization. The provider uses this sign-in; Terraform registers the cloud, so don't run `anyscale cloud register`:
   - `pip install anyscale --upgrade`
   - `anyscale login`
5. Git, to clone this repository.
6. A basic understanding of Terraform and infrastructure as code.

Use an Anyscale identity that can register clouds in your organization. The provider looks for a token in this order: the
`token` argument, `profile` or `ANYSCALE_PROFILE`, `ANYSCALE_CLI_TOKEN`, a `.anyscale/profile` file in the directory you run
Terraform in or a parent, the default profile in `~/.anyscale/config.yaml`, then `~/.anyscale/credentials.json` from
`anyscale login`. Combining `profile` or `ANYSCALE_PROFILE` with `token` or `ANYSCALE_CLI_TOKEN` causes an error. Local and
default profiles apply only when `~/.anyscale/config.yaml` defines a profile. Check which organization you'll use before
planning. Keep tokens out of Terraform files.

## Create the cloud

These steps create a new cloud from new AWS resources. If you already registered these resources with the CLI, skip to
[If you already registered this cloud with the CLI](#if-you-already-registered-this-cloud-with-the-cli). If Terraform
already manages the cloud, use its existing state and continue at [Finish the setup](#4-finish-the-setup).

### 1. Clone the repository

```bash
git clone https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules
cd terraform-aws-anyscale-cloudfoundation-modules/examples/anyscale-v2-commonname
```

Run from this directory: the module source is `../..`.

Before you set the inputs, check that the VPC `172.24.0.0/16` and its three public subnets fit your network. For EFS and
MemoryDB, start with [anyscale-v2-kitchensink](examples/anyscale-v2-kitchensink), which includes the control plane's
MemoryDB lookup permission. For customer-managed encryption, see [anyscale-v2-kms](examples/anyscale-v2-kms); this example
uses AES256 for S3.

### 2. Create `terraform.tfvars`

Terraform reads this file automatically. Start from this:

```hcl
aws_region                   = "us-east-2"
anyscale_cloud_name          = "my-anyscale-cloud"
anyscale_external_id         = "my-cloud-external-id"
customer_ingress_cidr_ranges = "203.0.113.10/32"
common_prefix                = "anyscale-tf-"
```

- `aws_region`: the AWS region for every resource. Choose one near your data and users.
- `anyscale_cloud_name`: the cloud's name in Anyscale. It can't be changed later, so choose a name that no other cloud in your organization uses.
- `anyscale_external_id`: a random string for the IAM trust policy. Enter **only your own part**: the example puts your Anyscale organization ID, from your token, and a dash in front of it (`org_1234567890abcdef-my-cloud-external-id`) and locks the control plane role's trust policy to the result. Choose a value that no other cloud in your organization uses.
  - If you already applied with your organization ID included in this value, keep that value exactly as it is.
  - In any case, don't change this value once the cloud exists. A different value replaces the cloud.
- `customer_ingress_cidr_ranges`: replace `203.0.113.10/32` with your public egress IPv4 address followed by `/32`, or with comma-separated trusted CIDRs and no spaces. This opens HTTPS; SSH stays off. Members of the security group can also reach each other.
- `common_prefix`: the start of the names of the created resources. At most 30 characters.

Leave `anyscale_cloud_id` unset for now: you set it after the first apply.

### 3. Plan, then apply

```bash
terraform init
terraform plan
```

Expect only creates. Before you apply, check in the Anyscale console, with an account that can see all clouds, that no
cloud has this name or uses these AWS resources. **The plan won't tell you**: it shows a create either way. If one exists
on these resources, set `anyscale_cloud_id` first and follow
[the import steps](#if-you-already-registered-this-cloud-with-the-cli). Otherwise the apply can take over the cloud and
change its settings, such as turning off automatic user access, lineage tracking and aggregated logs, or register the same
resources as a second cloud. If an unrelated cloud has the name, choose a fresh name and external ID and plan again.

```bash
terraform apply
```

The apply shows the plan again. Answer `yes` only if it also creates resources and nothing else.

### 4. Finish the setup

Run the following command and copy its result into `terraform.tfvars` as `anyscale_cloud_id`, replacing the sample ID below.

```bash
terraform output -raw anyscale_cloud_id
```

```hcl
anyscale_cloud_id = "cld_1234567890abcdef"
```

Run `terraform plan`. Expect only in-place updates that add cloud ID tags and tag conditions to selected control plane
permissions, including EC2 instance management. Stop if the plan proposes replacement or deletion. Run `terraform apply`
and confirm only if its plan still matches.

## If you already registered this cloud with the CLI

Use the original state, backend and workspace for these AWS resources. Confirm that the cloud's VPC, bucket and role ARNs
are this deployment's, and that the Anyscale token belongs to the cloud's organization.

1. Remove `anyscale_org_id` from your inputs, including any `-var` arguments. Add the existing cloud's name and ID to `terraform.tfvars`:

   ```hcl
   anyscale_cloud_name = "my-existing-cloud"
   anyscale_cloud_id   = "cld_1234567890abcdef"
   ```

   Leave `anyscale_external_id` as it is, even if your value already includes your organization ID. A different value replaces the cloud: the live one is deleted first, and creating its successor isn't guaranteed. If you no longer have the value, take the cloud's external ID and remove the first `<organization ID>-` from it.

   If the cloud was registered without an external ID, set `anyscale_external_id = null` in `terraform.tfvars`.

2. Run `terraform init -upgrade`, then `terraform plan`.

3. Expect `1 to import` and `0 to destroy`. Stop if Terraform proposes to add a cloud, create the VPC, roles or bucket, or replace or delete anything. Check the state and configuration against the live deployment. If the plan changes a setting you want to keep, such as `auto_add_user`, set it in `cloud.tf` and plan again.

4. Run `terraform apply`.

To keep using the CLI instead, stay on your current release of this module, or follow the
[anyscale-v2](examples/anyscale-v2) example.

## Delete the cloud and its AWS resources

Destroy permanently deletes the cloud, including an imported cloud, and its AWS resources. Stop workloads and back up
anything you need first. Empty the S3 bucket, including its versions and delete markers: otherwise the deletion can fail
after the cloud is already gone. If that happens, empty the bucket and run destroy again.

**Before you confirm, check that the plan shows `anyscale_cloud.this` with your cloud's ID marked for destruction.**
If the ID is wrong, answer `no`. If the cloud is missing, answer `no` unless you've independently confirmed that an
earlier destroy deleted it. To verify deletion, check the Anyscale console with an account that can see all clouds in
the correct organization. The token may have lost access or belong to another organization, and Terraform doesn't
always warn you. Going on would delete the network and IAM roles that the cloud still uses. Don't use `-auto-approve`.

```bash
terraform destroy
```

Terraform keeps the IAM roles and policies while Anyscale removes the service load balancers. Cloud deletion has 30 minutes
by default. Once the cloud enters `DELETING`, you can't undo it. If running clusters block the deletion, terminate them and
run destroy again.

After the cloud is deleted, remove `anyscale_cloud_id` from `terraform.tfvars` before you plan or apply this configuration
again. Otherwise Terraform fails with `Cannot import non-existent remote object`. `terraform destroy` still works with the
ID set.
