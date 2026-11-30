#設定まとめ
import os

# AWSのリージョン（東京）
AWS_REGION = os.getenv("AWS_REGION", "ap-northeast-1")

# 利用料金が安いAIモデル「Amazon Nova Lite」を指定
MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "apac.amazon.nova-lite-v1:0")

# 既存の気象データが入っているデータベースと作業グループ
ATHENA_DATABASE = os.getenv("ATHENA_DATABASE", "weather_pipeline_db")
ATHENA_WORKGROUP = os.getenv("ATHENA_WORKGROUP", "aws-bedrock-weather-analyst-workgroup")
ATHENA_OUTPUT_LOCATION = os.getenv(
    "ATHENA_OUTPUT_LOCATION",
    "s3://weather-pipeline-datalake-493309513612/athena-results/"
)
