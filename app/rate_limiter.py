from datetime import datetime, timezone, timedelta
import streamlit as st

GUEST_DAILY_LIMIT = 10
JST = timezone(timedelta(hours=9))


@st.cache_resource
def _get_usage_store() -> dict[str, int]:
    return {}


def _today_key(username: str) -> str:
    today_str = datetime.now(JST).strftime("%Y-%m-%d")
    return f"{today_str}:{username}"


def is_unlimited_user(username: str) -> bool:
    admin_user = "admin"
    try:
        if "APP_USERNAME" in st.secrets:
            admin_user = str(st.secrets["APP_USERNAME"])
    except Exception:
        pass
    return username in (admin_user, "local_dev")


def get_remaining_quota(username: str) -> int | None:
    if is_unlimited_user(username):
        return None

    store = _get_usage_store()
    used = store.get(_today_key(username), 0)
    return max(0, GUEST_DAILY_LIMIT - used)


def can_execute_query(username: str) -> bool:
    remaining = get_remaining_quota(username)
    if remaining is None:
        return True
    return remaining > 0


def record_query_usage(username: str) -> None:
    if is_unlimited_user(username):
        return

    store = _get_usage_store()
    key = _today_key(username)
    store[key] = store.get(key, 0) + 1
