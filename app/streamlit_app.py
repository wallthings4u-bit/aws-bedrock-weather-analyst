import os
import sys
import streamlit as st

# ブラウザのタブタイトル（必ず最初のStreamlitコマンドとして実行する）
st.set_page_config(
    page_title="気象 × 株価 AI アナリスト",
    page_icon="📊",
    layout="centered",
)

# app/ と src/ の両方をパスに追加して、どこから実行されても確実に読み込めるようにする
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(CURRENT_DIR)
sys.path.append(os.path.abspath(os.path.join(CURRENT_DIR, "..", "src")))

from auth import check_login  # noqa: E402

if not check_login():
    st.stop()

from handler import ask_weather_ai  # noqa: E402
from sql_validator import SQLValidationError  # noqa: E402


# 画面の初期状態（会話履歴と画面表示用のリスト）を準備する
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "messages" not in st.session_state:
    st.session_state.messages = []

# --- サイドバー（左側のメニュー） ---
with st.sidebar:
    st.header("⚙️ 操作メニュー")
    st.markdown("自然言語で気象データレイク（S3 / Glue / Athena）を分析できます。")

    # 会話をリセットするボタン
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

# メイン画面のタイトル（50行目付近）
st.title("📊 気象 × 株価 AI アナリスト")
st.caption("Amazon Bedrock × AWS Athena による複数データレイク横断の自然言語分析")

# これまでの会話（吹き出し）を順番に画面へ表示する
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        # AIの回答には、裏で実行したSQLと取得データを折りたたみで表示する
        if msg["role"] == "assistant" and msg.get("sql"):
            with st.expander("🔍 裏で実行されたSQLと取得データを見る"):
                st.code(msg["sql"], language="sql")
                if msg.get("data"):
                    st.dataframe(msg["data"], use_container_width=True)

# 画面下の入力欄（またはサイドバーのサンプルボタン）から質問を受け取る
prompt = st.chat_input("気象データについて質問してください（例: 昨日の東京の天気は？）")
if selected_sample:
    prompt = selected_sample

# 質問が入力されたときの処理
if prompt:
    # 1. ユーザーの質問を画面に表示して履歴に保存
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 2. AIに問い合わせて回答を作る（処理中はスピナーを表示）
    with st.chat_message("assistant"):
        with st.spinner("AIがSQLを作成してAthenaで検索中..."):
            try:
                result = ask_weather_ai(prompt, st.session_state.chat_history)
                answer = result["answer"]
                sql = result["generated_sql"]
                data = result["data"]

                # 会話の記憶を更新する
                st.session_state.chat_history = result["history"]

                # 回答とSQL・データを画面に表示
                st.markdown(answer)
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

            except SQLValidationError as e:
                error_msg = f"🛡️ セキュリティブロック: {str(e)}"
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})
            except Exception as e:
                error_msg = f"⚠️ エラーが発生しました: {str(e)}"
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})
