import json
from athena_client import execute_query
from bedrock_client import (
    generate_sql,
    get_jst_today,
    summarize_results,
    summarize_results_stream,
)
from sql_validator import validate_and_sanitize_sql, SQLValidationError


def fetch_weather_data(question: str, history: list[dict] = None) -> tuple[str, list[dict]]:
    """SQL生成・検証・Athena検索（および当日データ空時のフォールバック再検索）を実行する"""
    if history is None:
        history = []

    raw_sql = generate_sql(question, history)
    safe_sql = validate_and_sanitize_sql(raw_sql)
    records = execute_query(safe_sql)

    today_str = get_jst_today()
    if not records and "weather_daily" in safe_sql and today_str in safe_sql:
        fallback_sql = (
            "SELECT date, city, weather_desc, temp_max, temp_min, precipitation_sum, humidity_mean "
            "FROM weather_pipeline_db.weather_daily "
            "WHERE date = (SELECT MAX(date) FROM weather_pipeline_db.weather_daily) "
            "LIMIT 100"
        )
        safe_sql = validate_and_sanitize_sql(fallback_sql)
        records = execute_query(safe_sql)

    return safe_sql, records


def ask_weather_ai(question: str, history: list[dict] = None) -> dict:
    if history is None:
        history = []

    safe_sql, records = fetch_weather_data(question, history)
    answer = summarize_results(question, history, records)

    new_history = history + [
        {
            "question": question,
            "sql": safe_sql,
            "data": records,
            "answer": answer,
        }
    ]

    return {
        "question": question,
        "generated_sql": safe_sql,
        "row_count": len(records),
        "data": records,
        "answer": answer,
        "history": new_history,
    }


def stream_weather_answer(question: str, history: list[dict], records: list[dict]):
    """ストリーミングで回答を生成するジェネレータ"""
    return summarize_results_stream(question, history, records)


def lambda_handler(event, context):
    body = json.loads(event["body"]) if isinstance(event.get("body"), str) else event
    question = body.get("question", "").strip()
    history = body.get("history", [])

    if not question:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": "質問文（question）を入力してください。"}, ensure_ascii=False),
        }

    try:
        result = ask_weather_ai(question, history)
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(result, ensure_ascii=False),
        }
    except SQLValidationError as e:
        return {"statusCode": 403, "body": json.dumps({"error": str(e)}, ensure_ascii=False)}
    except Exception as e:
        return {"statusCode": 500, "body": json.dumps({"error": f"エラー: {str(e)}"}, ensure_ascii=False)}
