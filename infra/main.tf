locals {
  snapshot_dir = abspath(var.snapshot_dir)
  manifest     = jsondecode(file("${local.snapshot_dir}/manifest.json"))
  snapshot_id  = local.manifest.snapshot_id
  tables       = toset(["team_season_metrics", "midfielder_season_metrics"])
  arrow_types  = { int64 = "bigint", double = "double", string = "string" }
  database     = replace(var.project_name, "-", "_")
}

resource "aws_s3_bucket" "analytics" {
  for_each      = toset(["curated", "queries"])
  bucket        = "${var.project_name}-${var.aws_account_id}-${var.aws_region}-${each.key}"
  force_destroy = false
}

resource "aws_s3_bucket_public_access_block" "analytics" {
  for_each                = aws_s3_bucket.analytics
  bucket                  = each.value.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "analytics" {
  for_each = aws_s3_bucket.analytics
  bucket   = each.value.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "analytics" {
  for_each = aws_s3_bucket.analytics
  bucket   = each.value.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_object" "table" {
  for_each      = local.tables
  bucket        = aws_s3_bucket.analytics["curated"].id
  key           = "snapshots/${local.snapshot_id}/${each.key}/part-00000.parquet"
  source        = "${local.snapshot_dir}/${each.key}.parquet"
  source_hash   = filesha256("${local.snapshot_dir}/${each.key}.parquet")
  content_type  = "application/vnd.apache.parquet"
  storage_class = "STANDARD"

  lifecycle {
    create_before_destroy = true
    precondition {
      condition     = can(regex("^[a-f0-9]{64}$", local.snapshot_id)) && toset(keys(local.manifest.tables)) == local.tables
      error_message = "Supply an ETL manifest with a SHA-256 snapshot ID and both expected marts."
    }
    precondition {
      condition     = filesha256("${local.snapshot_dir}/${each.key}.parquet") == local.manifest.tables[each.key].sha256
      error_message = "A Parquet file differs from its manifest checksum. Rebuild or verify the local snapshot."
    }
    precondition {
      condition     = alltrue([for column in local.manifest.tables[each.key].schema : contains(keys(local.arrow_types), column.type)])
      error_message = "The manifest includes a column type without a Glue mapping."
    }
  }

  depends_on = [aws_s3_bucket_server_side_encryption_configuration.analytics, aws_s3_bucket_public_access_block.analytics]
}

resource "aws_s3_object" "manifest" {
  bucket       = aws_s3_bucket.analytics["curated"].id
  key          = "snapshots/${local.snapshot_id}/manifest.json"
  source       = "${local.snapshot_dir}/manifest.json"
  source_hash  = filesha256("${local.snapshot_dir}/manifest.json")
  content_type = "application/json"
  depends_on   = [aws_s3_object.table]

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_glue_catalog_database" "analytics" {
  name = local.database
}

resource "aws_glue_catalog_table" "mart" {
  for_each      = local.tables
  name          = each.key
  database_name = aws_glue_catalog_database.analytics.name
  table_type    = "EXTERNAL_TABLE"
  parameters = {
    EXTERNAL       = "TRUE"
    classification = "parquet"
    snapshot_id    = local.snapshot_id
  }
  storage_descriptor {
    location      = "s3://${aws_s3_bucket.analytics["curated"].bucket}/snapshots/${local.snapshot_id}/${each.key}/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"
    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
    }
    dynamic "columns" {
      for_each = local.manifest.tables[each.key].schema
      content {
        name = columns.value.name
        type = lookup(local.arrow_types, columns.value.type, "unsupported")
      }
    }
  }
  depends_on = [aws_s3_object.manifest]
}

resource "aws_athena_workgroup" "analytics" {
  name          = var.project_name
  force_destroy = false
  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = true
    bytes_scanned_cutoff_per_query     = var.query_scan_limit_bytes
    engine_version {
      selected_engine_version = "Athena engine version 3"
    }
    result_configuration {
      output_location       = "s3://${aws_s3_bucket.analytics["queries"].bucket}/results/"
      expected_bucket_owner = var.aws_account_id
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
  depends_on = [aws_s3_bucket_server_side_encryption_configuration.analytics]
}

resource "aws_athena_named_query" "verification" {
  name      = "${var.project_name}-row-counts"
  workgroup = aws_athena_workgroup.analytics.name
  database  = aws_glue_catalog_database.analytics.name
  query     = file("${path.module}/queries/row_counts.sql")
}

resource "aws_athena_named_query" "liverpool" {
  name      = "${var.project_name}-liverpool-profile"
  workgroup = aws_athena_workgroup.analytics.name
  database  = aws_glue_catalog_database.analytics.name
  query     = file("${path.module}/queries/liverpool.sql")
}
