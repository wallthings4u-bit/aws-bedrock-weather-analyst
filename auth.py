#ログイン認証ガード
import os
import streamlit as st


def check_login() -> bool:
    """
    ログイン状態をチェックし、未ログインならログイン画面を表示する。
    ログイン成功なら True、未ログインなら False を返す。
    """
    # すでにログイン済みならそのまま画面を通す
    if st.session_state.get("authenticated", False):
        return True

    # Secrets（本番の金庫）または環境変数から正解のIDとパスワードを取得する
    # ※ローカル開発時で設定がない場合は、認証をスキップしてすぐ使えるようにする
    valid_user = None
    valid_pass = None

    try:
        if "APP_USERNAME" in st.secrets and "APP_PASSWORD" in st.secrets:
            valid_user = st.secrets["APP_USERNAME"]
            valid_pass = st.secrets["APP_PASSWORD"]
    except Exception:
        pass

    if not valid_user:
        valid_user = os.getenv("APP_USERNAME")
        valid_pass = os.getenv("APP_PASSWORD")

    # ID/パスワードが未設定（ローカル開発時）なら認証なしでOKにする
    if not valid_user or not valid_pass:
        return True

    # --- ログインフォームの表示 ---
    st.title("🔐 ログイン認証")
    st.caption("この AI データ分析基盤を利用するには、ID とパスワードを入力してください。")

    with st.form("login_form"):
        username = st.text_input("ユーザーID")
        password = st.text_input("パスワード", type="password")
        submitted = st.form_submit_button("ログイン", use_container_width=True)

        if submitted:
            if username == valid_user and password == valid_pass:
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error("ユーザーID または パスワードが正しくありません。")

    return False
