# ---------------------------------------------------------------------------------------------------------------------
# Anyscale v2 Stack Kitchen Sink Example
# ---------------------------------------------------------------------------------------------------------------------
output "anyscale_cloud_id" {
  description = "The ID of the registered Anyscale Cloud. After the first apply, set the anyscale_cloud_id variable to this value and apply again."
  value       = anyscale_cloud.this.id
}

output "anyscale_cloud_name" {
  description = "The name of the registered Anyscale Cloud."
  value       = anyscale_cloud.this.name
}
