output "database_name" {
  value = aws_glue_catalog_database.analytics.name
}

output "workgroup_name" {
  value = aws_athena_workgroup.analytics.name
}

output "snapshot_s3_uri" {
  value = "s3://${aws_s3_bucket.analytics["curated"].bucket}/snapshots/${local.snapshot_id}/"
}

output "query_results_s3_uri" {
  value = "s3://${aws_s3_bucket.analytics["queries"].bucket}/results/"
}

output "expected_row_counts" {
  value = { for name in local.tables : name => local.manifest.tables[name].rows }
}

output "named_query_ids" {
  value = {
    row_counts = aws_athena_named_query.verification.id
    liverpool  = aws_athena_named_query.liverpool.id
  }
}
