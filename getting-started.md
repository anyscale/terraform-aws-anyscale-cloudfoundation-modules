# Getting Started: An Anyscale Cloud on AWS

In this guide you build the AWS resources that an Anyscale Cloud runs on, all sharing a common name prefix, and register
the cloud with the [Anyscale Terraform provider](https://registry.terraform.io/providers/anyscale/anyscale/latest) in the
same `terraform apply`, from your laptop. It uses the [anyscale-v2-commonname](examples/anyscale-v2-commonname) example,
which calls this repository's root module.

The example builds:

- An Anyscale Cloud that uses the resources below
- A VPC with an internet gateway, route tables, and publicly routed subnets (no private subnets)
- Security groups that allow access to the clusters from the addresses you choose
- IAM roles for the control plane and the data plane, with additional policies on the data plane role: CloudWatch Logs access and two read-only AWS managed policies
- An S3 bucket and bucket policy

It does not build private subnets or firewalls, EFS for NFS-mounted cluster storage, or MemoryDB for Services head node high
availability. The [other examples](examples/) add those; [anyscale-v2-privatesubnets](examples/anyscale-v2-privatesubnets) is
the private networking variant.

## Before you start

You need:

1. An AWS account, and a user or role that can create the VPC, S3 and security group resources above, and the IAM roles, policies and instance profiles. The PowerUserAccess managed policy isn't enough on its own: it grants full access to AWS services and resources but excludes IAM, and this example creates IAM resources. If a service account runs Terraform, give that identity the same permissions.
2. Terraform 1.9.0 or later, or OpenTofu 1.9.0 or later.
   - On a Mac with `brew`: `brew install hashicorp/tap/terraform`
   - Other [Terraform](https://developer.hashicorp.com/terraform/tutorials/gcp-get-started/install-cli) or [OpenTofu](https://opentofu.org/docs/intro/install/) install options
3. The AWS CLI, to sign in to the account: `brew install awscli`, or the [other install options](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html).
4. The Anyscale CLI, signed in to your Anyscale organization:
   - `pip install anyscale --upgrade`
   - `anyscale login`
5. Git, to clone this repository.
6. A basic understanding of Terraform and infrastructure as code.

The examples read your Anyscale API token from the `ANYSCALE_CLI_TOKEN` environment variable, or from the file that
`anyscale login` writes. Don't put a token in a Terraform file.

## Create the cloud

### 1. Clone the repository

```bash
git clone https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules
cd terraform-aws-anyscale-cloudfoundation-modules/examples/anyscale-v2-commonname
```

Run the example from its folder in a checkout of this repository: it loads the module from `../..`.

### 2. Create `terraform.tfvars`

Terraform reads this file automatically. Start from this:

```hcl
aws_region                   = "us-east-2"
anyscale_cloud_name          = "my-anyscale-cloud"
anyscale_external_id         = "my-cloud-external-id"
customer_ingress_cidr_ranges = "203.0.113.10/32" # the addresses that need to reach your clusters
common_prefix                = "anyscale-tf-"
```

- `aws_region`: the AWS region for every resource.
- `anyscale_cloud_name`: the cloud's name in Anyscale. It can't be changed later, so choose a name that no other cloud in your organization uses.
- `anyscale_external_id`: a string of your choosing for the IAM trust policy. Enter **only your own part**: the example puts your Anyscale organization ID, from your token, and a dash in front of it (`org_1234567890abcdef-my-cloud-external-id`) and locks the control plane role's trust policy to the result. Choose a value that no other cloud in your organization uses.
  - If you already applied with your organization ID included in this value, keep that value exactly as it is.
  - In any case, don't change this value once the cloud exists. A different value replaces the cloud.
- `customer_ingress_cidr_ranges`: the addresses that need to reach your clusters, such as your office, VPN or CI/CD egress addresses. `0.0.0.0/0` works, but lets anyone reach them.
- `common_prefix`: the start of the names of the created resources. At most 30 characters.

Leave `anyscale_cloud_id` unset for now: you set it after the first apply.

### 3. Initialize, plan and apply

```bash
terraform init
terraform plan
terraform apply
```

`terraform init` downloads the AWS, Random and Anyscale providers. Read the plan: it should create the AWS resources and
the Anyscale Cloud, and destroy nothing. Respond `yes` when you are ready.

If the plan ends with a `cloud_not_already_registered` warning, stop and read
[If you already registered this cloud with the CLI](#if-you-already-registered-this-cloud-with-the-cli). The warning
doesn't block an apply. Applying would take over a cloud that has this name, which can turn off its automatic user
access, lineage tracking and aggregated logs. With a different name, it registers a second cloud on the same AWS
resources.

### 4. Finish the setup

The apply prints the outputs. Take the cloud's ID and set it in `terraform.tfvars`:

```bash
terraform output -raw anyscale_cloud_id
```

```hcl
anyscale_cloud_id = "cld_1234567890abcdef"
```

Then apply again:

```bash
terraform apply
```

These are in-place changes: they add the `anyscale-cloud-id` tag to the AWS resources, and they limit the control plane
role to cluster instances that carry that tag. The plan should show nothing to destroy. The cloud is now fully set up:
run clusters and services from the Anyscale console or CLI.

## If you already registered this cloud with the CLI

If these AWS resources are already registered as an Anyscale Cloud, for example with the Anyscale CLI, Terraform can
import that cloud instead of creating a new one. This uses the Terraform state you already have for these AWS resources.
If the plan wants to create the VPC, the roles or the bucket, or to add a cloud, stop: the configuration and the state
don't match.

1. Add the existing cloud's name and ID to `terraform.tfvars`:

   ```hcl
   anyscale_cloud_name = "my-existing-cloud"
   anyscale_cloud_id   = "cld_1234567890abcdef"
   ```

   Leave `anyscale_external_id` as it is, even if your value already includes your organization ID. A different value replaces the cloud. If you no longer have the value, take the cloud's external ID and remove the first `<organization ID>-` from it.

2. Run `terraform init -upgrade`, then `terraform plan`.

3. Read the plan. It should say `1 to import` and `0 to destroy`. If it says the cloud must be replaced, stop and make the configuration match the existing cloud. If the plan changes a setting you want to keep, such as `auto_add_user`, add that setting to `cloud.tf`.

4. Run `terraform apply`.

If the cloud was registered without an external ID, this example can't match it: stop and stay on the module release you
already use. To keep registering clouds with the CLI, do the same, or follow the
[anyscale-v2](examples/anyscale-v2) example, which still registers clouds with the CLI.

## Delete the cloud and its AWS resources

```bash
terraform destroy
```

This deletes the Anyscale Cloud as well as the AWS resources, and it can't be undone.

- Terraform deletes the cloud first and the IAM roles last, so Anyscale can still remove the cloud's load balancers.
- Removing the load balancers takes several minutes, and the deletion fails if it takes longer than 30 minutes.
- If clusters are still running, the cloud's deletion fails and the cloud stays in `DELETING`. Terminate the clusters and run `terraform destroy` again; once a cloud is `DELETING`, the deletion can't be undone.
- If the S3 bucket has objects and `anyscale_s3_force_destroy` is `false`, the bucket delete fails after the cloud is already gone. Empty the bucket, or set `anyscale_s3_force_destroy = true`.
- Destroy also deletes an imported cloud. To keep the cloud, don't destroy its AWS resources.

## Decisions to make before you deploy

`terraform.tfvars` covers most of the choices. The rest are in `main.tf` and `cloud.tf`:

1. **Region**: `aws_region`. Use an AWS commercial region, in or near where your data and users are. Anyscale doesn't run in China or GovCloud regions.
2. **Who can connect**: `customer_ingress_cidr_ranges`. Keep it as narrow as you can: addresses outside it can't reach your clusters.
3. **Names and tags**: `common_prefix` (at most 30 characters), `anyscale_deploy_env` (`production`, `test` or `development`), and `tags`.
4. **Network size**: the example fixes the VPC to `172.24.0.0/16` with three public subnets. Change the CIDR lists in `main.tf` if they clash with a network you already connect to.
5. **Optional components**: EFS and MemoryDB are off in this example. If you turn them on in `main.tf`, add the matching `file_storage` and `memorydb_cluster_name` settings to `cloud.tf` too, or Anyscale won't use them; [anyscale-v2-kitchensink](examples/anyscale-v2-kitchensink) shows both.
6. **Encryption**: the S3 bucket uses AES256 by default. [anyscale-v2-kms](examples/anyscale-v2-kms) shows a customer-managed KMS key for S3 and EFS.
