mock_provider "aws" {}

variables {
  aws_account_id = "123456789012"
  snapshot_dir   = "./tests/fixture"
}

run "snapshot_plan" {
  command = plan

  assert {
    condition     = length(aws_s3_object.table) == 2 && length(aws_glue_catalog_table.mart) == 2
    error_message = "Both marts must be uploaded and registered."
  }
  assert {
    condition     = alltrue([for bucket in aws_s3_bucket_public_access_block.analytics : bucket.block_public_acls && bucket.block_public_policy && bucket.ignore_public_acls && bucket.restrict_public_buckets])
    error_message = "All analytics buckets must block public access."
  }
  assert {
    condition     = aws_athena_workgroup.analytics.configuration[0].enforce_workgroup_configuration && aws_athena_workgroup.analytics.configuration[0].bytes_scanned_cutoff_per_query == 104857600
    error_message = "The workgroup must enforce its output location and scan cutoff."
  }
  assert {
    condition     = aws_glue_catalog_table.mart["team_season_metrics"].storage_descriptor[0].location == "s3://football-data-hub-123456789012-eu-west-2-curated/snapshots/${local.snapshot_id}/team_season_metrics/"
    error_message = "The catalog must read one table within the selected snapshot."
  }
  assert {
    condition     = aws_s3_object.table["team_season_metrics"].source_hash == local.manifest.tables.team_season_metrics.sha256
    error_message = "Uploaded table bytes must match the local manifest."
  }
}

run "reject_small_scan_limit" {
  command = plan
  variables {
    query_scan_limit_bytes = 100
  }
  expect_failures = [var.query_scan_limit_bytes]
}

run "reject_invalid_account" {
  command = plan
  variables {
    aws_account_id = "wrong-account"
  }
  expect_failures = [var.aws_account_id]
}

run "reject_corrupt_snapshot" {
  command = plan
  variables {
    snapshot_dir = "./tests/fixture-corrupt"
  }
  expect_failures = [aws_s3_object.table["team_season_metrics"]]
}
