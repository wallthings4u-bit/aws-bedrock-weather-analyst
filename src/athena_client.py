#データベース検索担当
import time
import boto3
from config import AWS_REGION, ATHENA_DATABASE, ATHENA_WORKGROUP, ATHENA_OUTPUT_LOCATION

# データベース検索サービス（Athena）を操作する窓口
client = boto3.client("athena", region_name=AWS_REGION)


def execute_query(sql: str, timeout_sec: int = 30) -> list[dict]:
    """安全チェック済みの検索文をAthenaに送り、実際の気象データを取り出す"""
    try:
        start_res = client.start_query_execution(
            QueryString=sql,
            QueryExecutionContext={"Database": ATHENA_DATABASE},
            WorkGroup=ATHENA_WORKGROUP,
            ResultConfiguration={"OutputLocation": ATHENA_OUTPUT_LOCATION},
        )
    except Exception as e:
        raise RuntimeError(f"Athenaクエリ受付エラー: {e} | 実行SQL: [{sql}]") from e

    query_execution_id = start_res["QueryExecutionId"]

    # 検索が終わるまで 0.3秒おきに様子を見に行く（最大30秒待つ）
    elapsed = 0.0
    interval = 0.3
    while elapsed < timeout_sec:
        status_res = client.get_query_execution(QueryExecutionId=query_execution_id)
        state = status_res["QueryExecution"]["Status"]["State"]

        if state == "SUCCEEDED":
            break
        if state in ("FAILED", "CANCELLED"):
            reason = status_res["QueryExecution"]["Status"].get("StateChangeReason", "原因不明のエラー")
            raise RuntimeError(f"データ検索が失敗しました ({state}): {reason} | 実行SQL: [{sql}]")

        time.sleep(interval)
        elapsed += interval
    else:
        raise TimeoutError(f"データ検索が {timeout_sec} 秒以内に終わりませんでした。")

    # 検索結果を受け取り、見出しと値をペアにして整理する
    results_res = client.get_query_results(QueryExecutionId=query_execution_id)
    rows = results_res["ResultSet"]["Rows"]

    if len(rows) <= 1:
        return []

    headers = [col.get("VarCharValue", "") for col in rows[0]["Data"]]    
    records = []
    for row in rows[1:]:
        values = [col.get("VarCharValue", None) for col in row["Data"]]
        records.append(dict(zip(headers, values)))

    return records
