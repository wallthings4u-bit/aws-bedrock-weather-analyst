import os
import streamlit as st


def _get_valid_users() -> dict[str, str]:
    users: dict[str, str] = {}

    try:
        if "users" in st.secrets:
            for user_id, password in st.secrets["users"].items():
                users[str(user_id)] = str(password)

        if "APP_USERNAME" in st.secrets and "APP_PASSWORD" in st.secrets:
            users[str(st.secrets["APP_USERNAME"])] = str(st.secrets["APP_PASSWORD"])
    except Exception:
        pass

    env_user = os.getenv("APP_USERNAME")
    env_pass = os.getenv("APP_PASSWORD")
    if env_user and env_pass:
        users[env_user] = env_pass

    return users


def check_login() -> bool:
    if st.session_state.get("authenticated", False):
        return True

    valid_users = _get_valid_users()

    if not valid_users:
        st.session_state["current_user"] = "local_dev"
        return True

    st.title("🔐 ログイン認証")
    st.caption("この AI データ分析基盤を利用するには、ID とパスワードを入力してください。")

    with st.form("login_form"):
        username = st.text_input("ユーザーID")
        password = st.text_input("パスワード", type="password")
        submitted = st.form_submit_button("ログイン", use_container_width=True)

        if submitted:
            if username in valid_users and valid_users[username] == password:
                st.session_state["authenticated"] = True
                st.session_state["current_user"] = username
                st.rerun()
            else:
                st.error("ユーザーID または パスワードが正しくありません。")

    return False
