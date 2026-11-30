import re

# 実行を禁止する危険な命令のリスト（データの削除、書き換え、表の破壊など）
FORBIDDEN_KEYWORDS = {
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
    "TRUNCATE", "REPLACE", "MERGE", "GRANT", "REVOKE",
    "MSCK", "UNLOAD", "CALL", "EXECUTE", "PREPARE", "DEALLOCATE", "WITH"
}


class SQLValidationError(Exception):
    """安全ではない検索文が見つかったときに発生させるエラー"""
    pass


def validate_and_sanitize_sql(raw_sql: str) -> str:
    """
    AIが作った検索文（SQL）が安全かどうかをチェックし、余計な文字を取り除く関数
    """
    # 中身が空っぽならエラーにする
    if not raw_sql or not raw_sql.strip():
        raise SQLValidationError("AIが作成した検索文が空でした。")

    # 万が一、前後に ```sql や ``` のような飾り記号がついていたら取り除く
    cleaned = re.sub(r"^```(?:sql)?\s*", "", raw_sql.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()

    # 一番後ろについているセミコロン（;）を1つだけ取り除く
    cleaned = cleaned.rstrip(";").strip()

    # メモ書き（コメント）を使った不正な命令の埋め込みを防ぐため、コメント部分を消す
    no_comments = re.sub(r"--.*?$", "", cleaned, flags=re.MULTILINE)
    no_comments = re.sub(r"/\*.*?\*/", "", no_comments, flags=re.DOTALL).strip()

    # 途中にセミコロン（;）が残っていたら「複数の命令を同時に実行しようとしている」とみなしてブロックする
    if ";" in no_comments:
        raise SQLValidationError("安全のため、複数の命令（セミコロン区切り）を一度に実行することは禁止されています。")

    # 命令の最初が「SELECT」で始まっているか確認する
    first_token_match = re.match(r"^\s*([A-Za-z]+)", no_comments)
    if not first_token_match or first_token_match.group(1).upper() != "SELECT":
        raise SQLValidationError("安全のため、データを読み取る命令（SELECT）以外は実行できません。")

    # シングルクォーテーション内の文字列を除いた部分に全角文字（日本語の解説文など）が含まれていたら弾く
    without_literals = re.sub(r"'[^']*'", "", no_comments)
    if re.search(r"[^\x00-\x7F]", without_literals):
        raise SQLValidationError("検索文に不正な日本語や全角文字が含まれているためブロックしました。")

    # 文章の中に「禁止リストの危険な単語」が混ざっていないか、単語ごとに分解してチェックする
    tokens = set(re.findall(r"\b[A-Za-z_]+\b", no_comments.upper()))
    detected_forbidden = tokens.intersection(FORBIDDEN_KEYWORDS)
    if detected_forbidden:
        raise SQLValidationError(
            f"安全のため、禁止された命令が含まれているためブロックしました: {', '.join(sorted(detected_forbidden))}"
        )

    # すべてのチェックをクリアした安全な検索文だけを返す
    return no_comments
