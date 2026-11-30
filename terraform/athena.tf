#Athena Workgroup 100MB上限の安全装置付き
# AI分析専用のAthenaワークグループ（1クエリあたりのスキャン上限を100MBに制限して高額課金を防止）
resource "aws_athena_workgroup" "ai_analyst_wg" {
  name          = "${var.project_name}-workgroup"
  force_destroy = true

  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = false
    # FinOps安全装置: 1回の検索で100MB以上スキャンしそうになったら自動停止
    bytes_scanned_cutoff_per_query = 104857600

    result_configuration {
      output_location = "s3://weather-pipeline-datalake-${data.aws_caller_identity.current.account_id}/athena-results/"

      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}
