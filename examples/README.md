# Examples for creating Anyscale related resources

These examples are for learning purposes and should be modified for your particular production use cases.

Every example except `anyscale-v2` registers the Anyscale Cloud with the Anyscale provider in the same apply, so one
apply creates the AWS resources and the cloud. `anyscale-v2` is the only example that leaves the registration to the
Anyscale CLI; see [its README](anyscale-v2/README.md) for why.

### anyscale-v2
This builds the fewest AWS resources needed to run Anyscale, with the fewest parameters:
  - IAM Roles
  - S3 Bucket
  - VPC with publicly routed subnets (no internal)
  - VPC Security Groups

It does not create EFS or register a Cloud. It also does not set an external ID, which the released provider handles
less well. This example registers the Anyscale Cloud with the Anyscale CLI, and its outputs include the command to do
it. For one apply that also registers the cloud, use [anyscale-v2-commonname](anyscale-v2-commonname/README.md).

### anyscale-v2-commonname
This builds the foundational Anyscale Cloud Resources with a Common Name including:
  - Anyscale Cloud
  - IAM Roles
  - S3 Bucket
  - VPC with publicly routed subnets (no internal)
  - VPC Security Groups allowing public from Anyscale

### anyscale-v2-existing-s3
This builds the resources required to run Anyscale, but requires an Existing S3 bucket:
  - Anyscale Cloud
  - IAM Roles
  - VPC with publicly routed subnets
  - VPC Security Groups
  - IAM policy that lets the roles use the existing S3 Bucket
  - EFS

### anyscale-v2-existing-vpc
This builds foundational Anyscale Cloud Resources but expects an existing VPC. It creates:
  - Anyscale Cloud
  - IAM Roles
  - S3 Bucket
  - VPC Security Groups allowing public from Anyscale
  - EFS
  - S3 gateway VPC endpoint in the existing VPC

### anyscale-v2-kitchensink
This uses as many non-contradicting variables as possible to create the resources needed for an Anyscale Cloud. It creates:
  - Anyscale Cloud
  - IAM Roles
  - S3 Bucket
  - VPC
  - VPC Security Groups
  - EFS
  - MemoryDB for HA Head nodes

### anyscale-v2-kms
This example creates and uses a KMS key to encrypt both S3 and EFS. It creates:
  - Anyscale Cloud
  - KMS Key
  - KMS Key Policy
  - IAM Roles
  - S3 Bucket encrypted with KMS
  - VPC
  - VPC Security Groups
  - EFS encrypted with KMS

### anyscale-v2-privatesubnets
This example creates a private networking solution for Anyscale. It requires a VPN or some other connectivity to manage end user traffic to the Anyscale Clusters. It creates:
  - Anyscale Cloud
  - IAM Roles
  - S3 Bucket
  - VPC with a Public Internet Gateway, Private Subnets with NAT Gateways
  - VPC Security Groups allowing only internal traffic inbound to the Anyscale Clusters
  - EFS
  - MemoryDB for HA Head nodes


<!-- BEGINNING OF PRE-COMMIT-TERRAFORM DOCS HOOK -->
<!-- END OF PRE-COMMIT-TERRAFORM DOCS HOOK -->
