# AIとのやり取り担当
from datetime import datetime, timezone, timedelta
import json
import re
import boto3
from config import AWS_REGION, MODEL_ID
from prompts import build_system_prompt

# AIサービス（Bedrock）を操作する窓口
client = boto3.client("bedrock-runtime", region_name=AWS_REGION)


def get_jst_today() -> str:
    """日本時間の「今日の日付（YYYY-MM-DD）」を返す"""
    jst = timezone(timedelta(hours=9))
    return datetime.now(jst).strftime("%Y-%m-%d")
PREFIX_PATTERN = r"^本日の確定データはまだ反映されていないため、[^\n。]+。\s*"


def format_history_text(history: list[dict]) -> str:
    """過去の会話履歴を、AIが読みやすい文章にまとめる"""
    if not history:
        return "（まだ過去の会話はありません）"

    lines = []
    # 直近5往復分だけを使ってコストと混乱を防ぐ
    for turn in history[-5:]:
        lines.append(f"Q: {turn.get('question', '')}")
        if turn.get("sql"):
            lines.append(f"  [実行したSQL]: {turn['sql']}")
        if turn.get("data") is not None:
            lines.append(f"  [取得データ]: {json.dumps(turn['data'], ensure_ascii=False)}")
        clean_answer = re.sub(PREFIX_PATTERN, "", turn.get("answer", ""))
        lines.append(f"A: {clean_answer}")
    return "\n".join(lines)

def generate_sql(question: str, history: list[dict]) -> str:
    """1回目のAI呼び出し：質問と会話履歴から、データ検索文（SQL）を作る"""
    system_prompt = build_system_prompt(get_jst_today())
    history_text = format_history_text(history)
    user_message = f"# これまでの会話履歴\n{history_text}\n\n# 今回の質問\n{question}"

    response = client.converse(
        modelId=MODEL_ID,
        system=[{"text": system_prompt}],
        messages=[{"role": "user", "content": [{"text": user_message}]}],
        inferenceConfig={"maxTokens": 512, "temperature": 0.0},
    )
    return response["output"]["message"]["content"][0]["text"]


def summarize_results(question: str, history: list[dict], records: list[dict]) -> str:
    """2回目のAI呼び出し：見つけたデータをもとに、チャットらしく短く日本語で答える"""
    history_text = format_history_text(history)
    prompt = (
        "あなたは気象データを案内するアシスタントです。\n"
        "ユーザーとのチャット形式の会話なので、前置きや長い説明は省き、質問に対して短く簡潔に（例:「那覇です」「22度です」「06時43分です」）日本語で答えてください。\n"
        "都市名が英語（例: Naha, Tokyo）で入っている場合は、自然な日本語（那覇、東京など）に直して答えてください。\n"
        "データが空の場合は「該当するデータが見つかりませんでした」と答えてください。\n"
        "【厳守】「本日の確定データはまだ反映されていないため〜」などの前置きや言い訳は一切書かず、質問の答えだけを1文で簡潔に出力してください。\n\n"
        f"# これまでの会話履歴\n{history_text}\n\n"
        f"# 今回の質問\n{question}\n\n"
        f"# 今回見つかったデータ\n{json.dumps(records, ensure_ascii=False)}"
    )
    response = client.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 256, "temperature": 0.1},
    )
    answer = response["output"]["message"]["content"][0]["text"].strip()

    # 「今日」「本日」「最新」「直近」を聞かれた場合のみ、Python側で確実に前置きを付与する
    if records and any(word in question for word in ("今日", "本日", "最新", "直近")):
        latest_date = records.get("date") or records.get("latest_trading_day")
        if latest_date:
            prefix = f"本日の確定データはまだ反映されていないため、最新の確定データ（{latest_date}分）をお伝えします。\n"
            if not answer.startswith("本日の確定データ"):
                answer = prefix + answer
    else:
        answer = re.sub(PREFIX_PATTERN, "", answer)

    return answer
