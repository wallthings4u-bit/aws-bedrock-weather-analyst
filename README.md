# 📊 気象 × 株価 AI データアナリスト（Amazon Bedrock × AWS Athena）

## 🌐 公開デモ環境（ブラウザですぐに試せます）

- **URL**: [https://analyst.wallthings4u.online](https://analyst.wallthings4u.online)
- **デモ用ログイン情報**: ユーザーID `guest` / パスワード `guest`（※公開環境保護のため1日10回までのクエリ制限を設けています）

既存のサーバーレスデータレイク基盤（`aws-weather-etl` および `aws-stock-ticker-etl`）に蓄積された **気象データ** と **株価データ** を、自然言語（日本語）で横断分析できる Text-to-SQL AI アプリケーションです。

### 処理の流れ（動作順）
~~~mermaid
flowchart LR
    User["👤 ユーザー<br/>(自然言語で質問)"] -->|HTTPS| App["Streamlit App<br/>(認証・1日10回制限)"]
    App -->|SQL生成・要約| Bedrock["Amazon Bedrock<br/>(Nova Lite)"]
    App -->|SQL検証後実行| Athena["AWS Athena<br/>(100MB上限)"]
    Athena -->|横断検索| S3[("S3 Data Lake<br/>気象 × 株価 Parquet")]

    classDef user fill:#24292F,stroke:#fff,stroke-width:2px,color:#fff
    classDef app fill:#FF4B4B,stroke:#232F3E,stroke-width:2px,color:#fff
    classDef ai fill:#8C4FFF,stroke:#232F3E,stroke-width:2px,color:#fff
    classDef analytics fill:#FF9900,stroke:#232F3E,stroke-width:2px,color:#fff
    classDef storage fill:#3F8624,stroke:#232F3E,stroke-width:2px,color:#fff

    class User user
    class App app
    class Bedrock ai
    class Athena analytics
    class S3 storage
~~~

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
4. **CI/CD パイプラインによる品質保証と自動デプロイ**:
   - `main` ブランチへのプッシュをトリガーに、GitHub Actions（`.github/workflows/ci.yml`）で **Pytest による回帰テスト・Ruff による静的解析・Terraform Validate・tfsec セキュリティ検査** を自動実行します。
   - 同時に Streamlit Community Cloud へ本番アプリが自動デプロイされます。

### CI/CD の流れ（自動テスト・デプロイ）
~~~mermaid
flowchart LR
    Dev["👨‍💻 開発者<br/>(git push main)"] --> Repo["GitHub リポジトリ<br/>(main ブランチ)"]
    Repo -->|CI: 自動テスト| GHA["GitHub Actions<br/>(ci.yml)"]
    Repo -->|CD: 自動デプロイ| StCloud["Streamlit Cloud<br/>(本番アプリ更新)"]
    GHA --> Pytest["Pytest & Ruff<br/>(回帰テスト・構文検査)"]
    GHA --> TFCheck["Terraform Validate & tfsec<br/>(IaC検証・脆弱性検査)"]

    classDef git fill:#24292F,stroke:#fff,stroke-width:2px,color:#fff
    classDef repo fill:#57606A,stroke:#fff,stroke-width:2px,color:#fff
    classDef gha fill:#2088FF,stroke:#232F3E,stroke-width:2px,color:#fff
    classDef app fill:#FF4B4B,stroke:#232F3E,stroke-width:2px,color:#fff
    classDef check fill:#3F8624,stroke:#232F3E,stroke-width:2px,color:#fff

    class Dev git
    class Repo repo
    class GHA gha
    class StCloud app
    class Pytest,TFCheck check
~~~

## 📁 ディレクトリ構成

```text
aws-bedrock-weather-analyst/
├── .github/workflows/ci.yml   # Pytest / Ruff / Terraform / tfsec 自動チェック
├── app/
│   ├── auth.py                # ログイン認証モジュール
│   ├── rate_limiter.py        # ゲストアカウント利用回数制限モジュール
│   └── streamlit_app.py       # チャットUI・生成SQL/取得データの可視化
├── src/
│   ├── config.py              # 環境変数・AWS設定
│   ├── prompts.py             # テーブル定義・パーティション最適化プロンプト
│   ├── sql_validator.py       # SQLインジェクション・破壊的クエリ防止ガード
│   ├── bedrock_client.py      # Amazon Bedrock (Converse API) 連携
│   ├── athena_client.py       # AWS Athena クエリ実行・結果整形
│   └── handler.py             # メイン処理・Lambdaハンドラー兼CLIテスト
├── terraform/
│   ├── provides.tf            # AWSプロバイダ・変数定義
│   ├── athena.tf              # 100MBスキャン制限付きAthenaワークグループ
│   ├── iam.tf                 # 最小権限IAMユーザー・ポリシー
│   └── outputs.tf             # 接続情報の出力定義
├── tests/
│   └── test_handler_and_prompts.py  # プロンプト・ガードレール・フォールバック回帰テスト
└── requirements.txt           # Python依存パッケージ定義
```

## 🚀 ローカルでの起動方法

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```
