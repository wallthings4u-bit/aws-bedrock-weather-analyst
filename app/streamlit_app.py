import os
import sys
import streamlit as st

st.set_page_config(
    page_title="気象 × 株価 AI アナリスト",
    page_icon="📊",
    layout="centered",
)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(CURRENT_DIR)
sys.path.append(os.path.abspath(os.path.join(CURRENT_DIR, "..", "src")))

from auth import check_login  # noqa: E402
from rate_limiter import (  # noqa: E402
    GUEST_DAILY_LIMIT,
    can_execute_query,
    get_remaining_quota,
    record_query_usage,
)

if not check_login():
    st.stop()

from handler import fetch_weather_data, stream_weather_answer  # noqa: E402
from sql_validator import SQLValidationError  # noqa: E402

current_user = st.session_state.get("current_user", "guest")

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("⚙️ 操作メニュー")
    st.caption(f"ログイン中: **{current_user}**")

    remaining = get_remaining_quota(current_user)
    if remaining is None:
        st.info("♾️ 利用回数制限: **無制限（管理者）**")
    else:
        st.info(f"🛡️ 本日の残り質問回数: **{remaining} / {GUEST_DAILY_LIMIT} 回**")

    if st.button("🗑️ 会話履歴をリセット", use_container_width=True):
        st.session_state.chat_history = []
        st.session_state.messages = []
        st.rerun()

    st.divider()
    st.subheader("💡 質問サンプル")
    st.caption("クリックするとそのまま質問できます")

    sample_questions = [
        "最新のテスラの株価と、その日の東京の天気は？",
        "前日比はどうでしたか？",
        "昨日の東京の天気は？",
        "昨日一番最高気温が高かった都市は？",
        "これまでの大阪の最高気温は？",
    ]

    selected_sample = None
    for q in sample_questions:
        if st.button(q, use_container_width=True):
            selected_sample = q

st.title("📊 気象 × 株価 AI アナリスト")
st.caption("Amazon Bedrock × AWS Athena による複数データレイク横断の自然言語分析")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and msg.get("sql"):
            with st.expander("🔍 裏で実行されたSQLと取得データを見る"):
                st.code(msg["sql"], language="sql")
                if msg.get("data"):
                    st.dataframe(msg["data"], use_container_width=True)

prompt = st.chat_input("気象データについて質問してください（例: 昨日の東京の天気は？）")
if selected_sample:
    prompt = selected_sample

if prompt:
    if not can_execute_query(current_user):
        st.warning(
            f"🚫 ゲストアカウントの本日の利用上限（{GUEST_DAILY_LIMIT}回）に達しました。"
            "明日（日本時間 0:00）に回数がリセットされます。"
        )
        st.stop()

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):

        try:
            with st.spinner("AIがSQLを作成してAthenaで検索中..."):
                sql, data = fetch_weather_data(prompt, st.session_state.chat_history)

            answer = st.write_stream(
                stream_weather_answer(prompt, st.session_state.chat_history, data)
            )

            record_query_usage(current_user)
            st.session_state.chat_history = st.session_state.chat_history + [
                {
                    "question": prompt,
                    "sql": sql,
                    "data": data,
                    "answer": answer,
                }
            ]

            with st.expander("🔍 裏で実行されたSQLと取得データを見る"):
                st.code(sql, language="sql")
                if data:
                    st.dataframe(data, use_container_width=True)

            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": answer,
                    "sql": sql,
                    "data": data,
                }
            )
            st.rerun()

        except SQLValidationError as e:
            error_msg = f"🛡️ セキュリティブロック: {str(e)}"
            st.error(error_msg)
            st.session_state.messages.append({"role": "assistant", "content": error_msg})
        except Exception as e:
            error_msg = f"⚠️ エラーが発生しました: {str(e)}"
            st.error(error_msg)
            st.session_state.messages.append({"role": "assistant", "content": error_msg})
