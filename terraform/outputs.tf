#出力設定専用ファイル
# Streamlit Community Cloud の Secrets（秘密の金庫）に登録するための情報を出力する

output "athena_workgroup_name" {
  description = "AI分析専用のAthenaワークグループ名"
  value       = aws_athena_workgroup.ai_analyst_wg.name
}

output "streamlit_iam_access_key_id" {
  description = "Streamlit専用の最小権限IAMアクセスキーID"
  value       = aws_iam_access_key.streamlit_app_key.id
}

output "streamlit_iam_secret_access_key" {
  description = "Streamlit専用の最小権限IAMシークレットキー（画面には隠して出力）"
  value       = aws_iam_access_key.streamlit_app_key.secret
  sensitive   = true
}
