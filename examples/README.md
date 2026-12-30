# Examples for creating Anyscale related resources

These examples are for learning. Change them to fit your needs before production use.

Each one creates IAM roles, security groups, a VPC and an S3 bucket, and registers the Anyscale Cloud with the Anyscale
provider in the same apply, except where the table says otherwise.

| Example | What sets it apart |
| ------- | ------------------ |
| [anyscale-v2-commonname](anyscale-v2-commonname/README.md) | All resources share a name prefix. Public subnets, no EFS. |
| [anyscale-v2-existing-s3](anyscale-v2-existing-s3/README.md) | Uses your S3 bucket. Public subnets and EFS. |
| [anyscale-v2-existing-vpc](anyscale-v2-existing-vpc/README.md) | Uses your VPC and subnets, and creates no S3 gateway endpoint. EFS. |
| [anyscale-v2-kitchensink](anyscale-v2-kitchensink/README.md) | Sets as many options as can work together. Private subnets with NAT gateways, EFS, and MemoryDB for head node high availability. |
| [anyscale-v2-kms](anyscale-v2-kms/README.md) | Creates a KMS key that encrypts S3 and EFS. Public subnets. |
| [anyscale-v2-privatesubnets](anyscale-v2-privatesubnets/README.md) | Private subnets with NAT gateways, EFS, and MemoryDB for head node high availability. You need a VPN or another private route to the clusters. |
| [anyscale-v2](anyscale-v2/README.md) | The exception: you register the cloud with the Anyscale CLI, without an explicit external ID. Fewest inputs, public subnets and EFS. |

<!-- BEGINNING OF PRE-COMMIT-TERRAFORM DOCS HOOK -->
<!-- END OF PRE-COMMIT-TERRAFORM DOCS HOOK -->
