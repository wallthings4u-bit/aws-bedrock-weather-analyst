# 📊 気象 × 株価 AI データアナリスト（Amazon Bedrock × AWS Athena）

## 🌐 公開デモ環境（ブラウザですぐに試せます）

- **URL** [https://analist.wallthings4u.online](https://analyst.wallthings4u.online/)
- **デモ用ログイン情報**: ユーザーID `guest` / パスワード `guest`（※公開環境保護のため1日10回までのクエリ制限を設けています）

既存のサーバーレスデータレイク基盤（`aws-weather-etl` および `aws-stock-ticker-etl`）に蓄積された **気象データ** と **株価データ** を、自然言語（日本語）で横断分析できる Text-to-SQL AI アプリケーションです。

### 処理の流れ（動作順）

1. **アクセス制御・レート制限**: Cloudflare と Streamlit を経由し、認証および1日10回のクエリ制限を実施。
2. **自然言語 → SQL 変換**: Amazon Bedrock が質問から Athena 用の SQL 文を生成。
3. **静的セキュリティ検証（Guardrail）**: 不正な入力をブロック。
4. **データレイク横断検索**: AWS Athena により S3 上の気象データと株価データを検索。
5. **回答生成**: 検索結果を Amazon Bedrock が日本語に要約して返却。

## 🏗️ アーキテクチャ概要

1. **自然言語 → SQL 変換（Amazon Bedrock / Amazon Nova Lite）**:
   ユーザーの質問文と会話履歴から、Athena 用の `SELECT` 文を自動生成します。複数テーブルの `JOIN`（日付キーでの気象×株価結合）やパーティション絞り込みにも対応しています。
2. **多層セキュリティガードレール（DevSecOps）**:
   - **アプリ層 (`src/sql_validator.py`)**: `SELECT` / `WITH` 以外の DDL・DML（`DROP`, `DELETE`, `INSERT` 等）やセミコロンによる複文インジェクションを機械的にブロックします。
   - **インフラ層 (`terraform/iam.tf`)**: 対象 S3 バケットへの「読み取り専用」権限のみを付与した最小権限 IAM を構築しています。
   - **画面認証 (`app/auth.py`)**: ログイン認証機能により、許可されたユーザーのみがアクセス可能です。
3. **待機コストゼロ・高額課金防止（FinOps）**:
   - 常時稼働のデータベースやベクトルDBを使わず、完全従量課金（Bedrock + Athena + Streamlit Community Cloud）で構成しています。
   - Athena Workgroup にスキャン上限（1クエリ最大 100MB）を設定し、意図しないフルスキャン課金を防止しています。

## 📁 ディレクトリ構成

```text
aws-bedrock-weather-analyst/
├── .github/workflows/ci.yml   # Terraform fmt / validate / tfsec 自動チェック
├── app/
│   ├── auth.py                # ログイン認証モジュール
│   └── streamlit_app.py       # チャットUI・生成SQL/取得データの可視化
├── src/
│   ├── config.py              # 環境変数・AWS設定
│   ├── prompts.py             # テーブル定義・パーティション最適化プロンプト
│   ├── sql_validator.py       # SQLインジェクション・破壊的クエリ防止ガード
│   ├── bedrock_client.py      # Amazon Bedrock (Converse API) 連携
│   ├── athena_client.py       # AWS Athena クエリ実行・結果整形
│   └── handler.py             # メイン処理・Lambdaハンドラー兼CLIテスト
└── terraform/
    ├── provides.tf           # AWSプロバイダ・変数定義
    ├── athena.tf              # 100MBスキャン制限付きAthenaワークグループ
    ├── iam.tf                 # 最小権限IAMユーザー・ポリシー
    └── outputs.tf             # 接続情報の出力定義
```

## 🚀 ローカルでの起動方法

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```
