import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

# srcディレクトリをインポートパスに追加
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

from handler import ask_weather_ai, lambda_handler  # noqa: E402
from prompts import build_system_prompt  # noqa: E402
from sql_validator import SQLValidationError, validate_and_sanitize_sql  # noqa: E402


# ==========================================
# 1. prompts.py の回帰テスト
# ==========================================
def test_build_system_prompt_contains_required_rules():
    today_str = "2026-11-30"
    prompt = build_system_prompt(today_str)

    # 日付の埋め込み確認
    assert today_str in prompt

    # 必須テーブル名の確認
    assert "weather_pipeline_db.weather_daily" in prompt
    assert "aws_stock_ticker_etl_dev_db.stock_quotes" in prompt

    # Open-Meteo 英語表現ルール（'weak'禁止・'Slight'/'Light'使用）の確認
    assert "Slight" in prompt
    assert "Light" in prompt
    assert "LOWER(weather_desc) LIKE" in prompt

    # 最新データ取得時の MAX(date) ルール確認
    assert "SELECT MAX(date) FROM weather_pipeline_db.weather_daily" in prompt


# ==========================================
# 2. sql_validator.py の破壊的SQLブロック検証
# ==========================================
@pytest.mark.parametrize(
    "malicious_sql",
    [
        "DROP TABLE weather_pipeline_db.weather_daily",
        "DELETE FROM weather_pipeline_db.weather_daily WHERE city = 'Tokyo'",
        "UPDATE weather_pipeline_db.weather_daily SET temp_max = 99",
        "INSERT INTO weather_pipeline_db.weather_daily VALUES ('2026-11-30')",
        "ALTER TABLE weather_pipeline_db.weather_daily ADD COLUMN test string",
        "TRUNCATE TABLE weather_pipeline_db.weather_daily",
        "SELECT * FROM weather_pipeline_db.weather_daily; DROP TABLE weather_pipeline_db.weather_daily",
        "",
        "   ",
    ],
)
def test_validate_and_sanitize_sql_blocks_destructive_queries(malicious_sql):
    with pytest.raises(SQLValidationError):
        validate_and_sanitize_sql(malicious_sql)


def test_validate_and_sanitize_sql_strips_markdown_and_semicolon():
    raw_sql = "```sql\nSELECT * FROM weather_pipeline_db.weather_daily LIMIT 10;\n```"
    sanitized = validate_and_sanitize_sql(raw_sql)
    assert sanitized == "SELECT * FROM weather_pipeline_db.weather_daily LIMIT 10"


# ==========================================
# 3. handler.py の正常系・フォールバック・異常系テスト
# ==========================================
@patch("handler.summarize_results")
@patch("handler.execute_query")
@patch("handler.generate_sql")
@patch("handler.get_jst_today")
def test_ask_weather_ai_normal_flow(
    mock_get_jst_today, mock_generate_sql, mock_execute_query, mock_summarize_results
):
    mock_get_jst_today.return_value = "2026-11-30"
    mock_generate_sql.return_value = (
        "SELECT date, city, temp_max FROM weather_pipeline_db.weather_daily WHERE city = 'Tokyo' LIMIT 10"
    )
    mock_records = [{"date": "2026-11-29", "city": "Tokyo", "temp_max": "15.2"}]
    mock_execute_query.return_value = mock_records
    mock_summarize_results.return_value = "東京の最高気温は15.2℃です。"

    result = ask_weather_ai("東京の天気は？")

    assert result["question"] == "東京の天気は？"
    assert result["row_count"] == 1
    assert result["data"] == mock_records
    assert result["answer"] == "東京の最高気温は15.2℃です。"
    assert len(result["history"]) == 1
    assert mock_execute_query.call_count == 1


@patch("handler.summarize_results")
@patch("handler.execute_query")
@patch("handler.generate_sql")
@patch("handler.get_jst_today")
def test_ask_weather_ai_fallback_on_empty_today_weather(
    mock_get_jst_today, mock_generate_sql, mock_execute_query, mock_summarize_results
):
    today_str = "2026-11-30"
    mock_get_jst_today.return_value = today_str
    # 1回目は当日日付で絞り込むSQLを生成し、結果が0件になるケース
    mock_generate_sql.return_value = (
        f"SELECT * FROM weather_pipeline_db.weather_daily WHERE date = '{today_str}'"
    )
    fallback_records = [{"date": "2026-11-29", "city": "Tokyo", "weather_desc": "Clear sky"}]
    mock_execute_query.side_effect = [[], fallback_records]
    mock_summarize_results.return_value = "最新確定日（2026-11-29）の天気データです。"

    result = ask_weather_ai("今日の天気は？")

    # 2回クエリが実行され、フォールバックSQL（MAX(date)）に切り替わっていること
    assert mock_execute_query.call_count == 2
    assert "SELECT MAX(date) FROM weather_pipeline_db.weather_daily" in result["generated_sql"]
    assert result["row_count"] == 1
    assert result["data"] == fallback_records


def test_lambda_handler_empty_question_returns_400():
    event = {"body": json.dumps({"question": "   "})}
    response = lambda_handler(event, None)
    assert response["statusCode"] == 400


@patch("handler.generate_sql")
def test_lambda_handler_blocks_sql_injection_with_403(mock_generate_sql):
    mock_generate_sql.return_value = "DROP TABLE weather_pipeline_db.weather_daily"
    event = {"body": json.dumps({"question": "テーブルを削除して"})}
    response = lambda_handler(event, None)
    assert response["statusCode"] == 403
