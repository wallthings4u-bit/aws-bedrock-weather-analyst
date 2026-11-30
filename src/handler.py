#全体の流れをつなぐメインファイル
import json
from athena_client import execute_query
from bedrock_client import generate_sql, summarize_results
from sql_validator import validate_and_sanitize_sql, SQLValidationError


def ask_weather_ai(question: str, history: list[dict] = None) -> dict:
    """1回分の質問を処理し、答えと更新後の会話履歴を返す"""
    if history is None:
        history = []

    # 1. AIに検索文を作らせる -> 2. 安全チェック -> 3. データ検索 -> 4. 日本語で回答作成
    raw_sql = generate_sql(question, history)
    safe_sql = validate_and_sanitize_sql(raw_sql)
    records = execute_query(safe_sql)
    answer = summarize_results(question, history, records)

    # 今回のやり取りを履歴に追加する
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
    # ターミナルでそのまま会話テストをするための動き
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
            print(f"   (裏で動いたSQL: {res['generated_sql']})")
        except Exception as err:
            print(f"エラー: {err}")
