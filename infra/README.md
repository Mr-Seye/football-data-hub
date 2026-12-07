# AWS analytics foundation

This configuration uploads one verified ETL snapshot to S3, registers its two Parquet tables in Glue and creates an Athena workgroup with saved verification queries. It provisions two private S3 buckets with SSE-S3 encryption and public access blocked. The workgroup enforces its result location, encryption and a default 100 MiB per-query scan cutoff.

The default region is `eu-west-2`. Set `aws_region` to the region you intend to use. Resource names include the project, AWS account and region. The AWS provider checks that the authenticated account matches `aws_account_id`.

## Prerequisites

- Python project dependencies installed from `requirements.txt`.
- Terraform 1.7 or later within version 1.x. CI uses 1.17.3 and the committed AWS provider lock file.
- AWS CLI and an authenticated AWS profile with permission to manage these S3, Glue and Athena resources. Use the standard AWS credential chain, such as an AWS SSO profile selected through `AWS_PROFILE`.
- Permission for the query principal to read the curated S3 objects, write query results, read Glue metadata, and start and inspect queries in the workgroup. Accounts governed by Lake Formation also need the corresponding catalog/data grants.

Terraform stores state locally for this first deployment. Keep that state with the deployment operator and use one operator at a time. State, local variable files, saved plans and generated test fixtures are ignored by Git. Retain the state when updating or tearing down this environment. Shared remote state is a later deployment milestone.

## Generate and deploy a snapshot

From the repository root, run the existing audit or downloader, then publish Parquet files.

```powershell
python etl.py data --output-dir curated
cd infra
Copy-Item terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars` with your AWS account ID, chosen region and the snapshot directory printed by the ETL command. Paths are relative to the `infra` working directory. A typical snapshot path is `../curated/<64-character-snapshot-id>`.

```powershell
aws sts get-caller-identity
terraform init
terraform plan -out=tfplan
terraform apply tfplan
terraform output
```

The plan checks Parquet bytes against the manifest checksums and maps the recorded Arrow column types to Glue types. Table objects are uploaded under `snapshots/<snapshot-id>/<table-name>/part-00000.parquet`. The manifest is uploaded after the tables, and the catalog locations are updated after the manifest. Each Glue location contains one table, keeping the JSON manifest and the other mart outside its scan path.

Terraform manages the selected snapshot's objects. Changing `snapshot_dir` uploads replacement objects before removing the previously managed objects. The two Glue table locations update individually during apply. Schedule updates when queries are idle and verify both tables after apply. This configuration serves one selected snapshot; retaining a catalog of historical cloud snapshots is a later publication feature.

## Verify the deployment

The outputs identify the database, workgroup, snapshot location, query-result location, expected row counts and saved query IDs. In the Athena console, select the output workgroup and database, then run the saved row-count and Liverpool-profile queries. The default 900-minute ETL snapshot should return 20 team rows and 121 midfielder rows. The expected-row-count output follows the supplied manifest if the minutes threshold changes. Liverpool's profile should show 38 matches, 5,827 qualifying forward passes and 1,590 interception-tagged events.

You can also start the row-count query from `infra` using the AWS CLI. Use the same region as `terraform.tfvars`.

```powershell
aws athena start-query-execution --work-group (terraform output -raw workgroup_name) --query-execution-context "Database=$(terraform output -raw database_name)" --query-string file://queries/row_counts.sql --region eu-west-2
aws athena get-query-execution --query-execution-id REPLACE_WITH_QUERY_ID --region eu-west-2
aws athena get-query-results --query-execution-id REPLACE_WITH_QUERY_ID --region eu-west-2
```

Wait for `SUCCEEDED` before retrieving results. If a query fails, inspect its state-change reason and the caller's S3, Glue, Athena and Lake Formation permissions. S3 storage and Athena queries are billed to the configured account. The scan cutoff applies per query and is configurable through `query_scan_limit_bytes`.

## Validate without deploying

From the repository root, generate a small Parquet fixture and run the Terraform checks. The test suite uses a mocked AWS provider and performs plan operations.

```powershell
python infra/tests/make_fixture.py
terraform -chdir=infra init -backend=false -lockfile=readonly
terraform -chdir=infra fmt -check -recursive
terraform -chdir=infra validate
terraform -chdir=infra test
```

Tests check both uploaded/catalog tables, the exact snapshot location, bucket privacy settings, workgroup settings, invalid account IDs, scan limits, and corrupt Parquet checksums. Mock tests validate the configuration. Live AWS deployment, account permissions and Athena query execution are verified through the deployment steps above.

## Teardown

The buckets use `force_destroy = false`. Terraform removes the objects and named queries it manages. Generated Athena query results remain in S3 until explicitly removed. If you intend to discard those query results, remove that output prefix before destroying the environment.

```powershell
aws s3 rm (terraform output -raw query_results_s3_uri) --recursive --region eu-west-2
terraform plan -destroy
terraform destroy
```

The first command deletes the generated query-result files. Review its output prefix before running it. Keep any objects you want to retain in a separate location before teardown. If extra objects exist elsewhere in a bucket, Terraform reports that the bucket is nonempty so you can decide how to handle them.
