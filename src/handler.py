# 全体の流れをつなぐメインファイル（Athenaデータレイク × リアルタイムAPIのハイブリッド構成）
import json
from athena_client import execute_query
from bedrock_client import generate_sql, summarize_results
from realtime_weather import fetch_today_weather_all_cities, is_realtime_weather_query
from sql_validator import validate_and_sanitize_sql, SQLValidationError


def ask_weather_ai(question: str, history: list[dict] = None) -> dict:
    """1回分の質問を処理し、答えと更新後の会話履歴を返す"""
    if history is None:
        history = []

    # 質問の意図に応じて「リアルタイムAPI」と「データレイク（Athena）」を自動振り分け
    if is_realtime_weather_query(question):
        records = fetch_today_weather_all_cities()
        executed_query_info = (
            "-- [Hybrid Routing] 本日のリアルタイム気象データ取得\n"
            "-- Source: Open-Meteo Forecast API (https://open-meteo.com)"
        )
    else:
        # 1. AIに検索文を作らせる -> 2. 安全チェック -> 3. Athenaでデータ検索
        raw_sql = generate_sql(question, history)
        executed_query_info = validate_and_sanitize_sql(raw_sql)
        records = execute_query(executed_query_info)

    # 4. 取得結果を踏まえて日本語で分かりやすく回答を作成
    answer = summarize_results(question, history, records)

    # 今回のやり取りを履歴に追加する
    new_history = history + [
        {
            "question": question,
            "sql": executed_query_info,
            "data": records,
            "answer": answer,
        }
    ]

    return {
        "question": question,
        "generated_sql": executed_query_info,
        "row_count": len(records),
        "data": records,
        "answer": answer,
        "history": new_history,
    }


def lambda_handler(event, context):
    """AWS Lambda（クラウド上の実行環境）から呼び出されるときの入り口"""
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


if __name__ == "__main__":
    print("=== 気象データ AI チャット（終了するには exit と入力） ===")
    chat_history = []
    while True:
        user_q = input("\nQ: ").strip()
        if not user_q:
            continue
        if user_q.lower() in ("exit", "quit"):
            break

        try:
            res = ask_weather_ai(user_q, chat_history)
            chat_history = res["history"]
            print(f"A: {res['answer']}")
            print(f"   (裏で動いた処理: {res['generated_sql']})")
        except Exception as err:
            print(f"エラー: {err}")
