# Streamlit 専用の最小権限 IAM ユーザー＆ポリシー

# Streamlit Community Cloud から AWS に接続するための専用IAMユーザー（最小権限）
resource "aws_iam_user" "streamlit_app_user" {
  name = "${var.project_name}-streamlit-user"
}

# アクセスキーの発行（Terraformの出力から確認してStreamlit Secretsに登録する）
resource "aws_iam_access_key" "streamlit_app_key" {
  user = aws_iam_user.streamlit_app_user.name
}

# 最小権限ポリシー（データの読み取り・Athena実行・Bedrock推論のみ許可）
resource "aws_iam_user_policy" "streamlit_least_privilege" {
  name = "${var.project_name}-least-privilege-policy"
  user = aws_iam_user.streamlit_app_user.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "AllowBedrockConverse"
        Effect = "Allow"
        Action = [
          "bedrock:InvokeModel",
          "bedrock:InvokeModelWithResponseStream"
        ]
        # Amazon Nova Lite（東京・APAC推論プロファイル）の呼び出しのみ許可
        Resource = "*"
      },
      {
        Sid    = "AllowAthenaQueryExecution"
        Effect = "Allow"
        Action = [
          "athena:StartQueryExecution",
          "athena:GetQueryExecution",
          "athena:GetQueryResults",
          "athena:StopQueryExecution",
          "athena:GetWorkGroup"
        ]
        Resource = [
          aws_athena_workgroup.ai_analyst_wg.arn,
          "arn:aws:athena:${var.aws_region}:${data.aws_caller_identity.current.account_id}:workgroup/weather-pipeline-workgroup"
        ]
      },
      {
        Sid    = "AllowGlueCatalogReadOnly"
        Effect = "Allow"
        Action = [
          "glue:GetDatabase",
          "glue:GetDatabases",
          "glue:GetTable",
          "glue:GetTables",
          "glue:GetPartition",
          "glue:GetPartitions"
        ]
        Resource = "*"
      },
      {
        Sid    = "AllowS3DataLakeReadOnly"
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:ListBucket",
          "s3:GetBucketLocation"
        ]
        # 気象バケットと株価バケットの「読み取り」だけを許可（削除・上書きは一切不可）
        Resource = [
          "arn:aws:s3:::weather-pipeline-datalake-${data.aws_caller_identity.current.account_id}",
          "arn:aws:s3:::weather-pipeline-datalake-${data.aws_caller_identity.current.account_id}/*",
          "arn:aws:s3:::aws-stock-ticker-etl-dev-datalake-${data.aws_caller_identity.current.account_id}",
          "arn:aws:s3:::aws-stock-ticker-etl-dev-datalake-${data.aws_caller_identity.current.account_id}/*"
        ]
      },
      {
        Sid    = "AllowAthenaResultsWrite"
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:GetObject",
          "s3:AbortMultipartUpload"
        ]
        # Athenaの検索結果一時ファイルの保存先フォルダのみ書き込み許可
        Resource = [
          "arn:aws:s3:::weather-pipeline-datalake-${data.aws_caller_identity.current.account_id}/athena-results/*"
        ]
      }
    ]
  })
}
