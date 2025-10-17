# GitHub Actions Note Automation Workflow

note.comの記事作成をGitHub Actions上で自動化するためのテンプレートです。  
Claude Code SDKでリサーチとドラフトを生成し、Tavily検索で参照元を収集し、Playwrightベースの`note-post-mcp`で下書きを保存します。

## 事前準備

1. **依存関係のインストール**
   ```bash
   npm install
   npm run prepare-dirs
   ```
   PlaywrightのブラウザーはActions上で自動インストールされますが、ローカル検証では `npx playwright install chromium` を実行してください。

2. **noteログインセッションの取得**
   - `NOTE_POST_MCP_STATE_PATH=note-state.json npx note-post-mcp login`
   - 成功すると`note-state.json`が生成されます。Base64化してGitHub Secretsに登録します。
     ```bash
     base64 -i note-state.json | pbcopy
     ```

3. **必要なGitHub Secrets**
   | 名前 | 内容 |
   |------|------|
   | `ANTHROPIC_API_KEY` | Claude APIキー |
   | `TAVILY_API_KEY` | Tavily Search APIキー |
   | `NOTE_STATE_B64` | `note-state.json`をBase64化した文字列（任意。手動レビューで下書き保存をスキップする場合は未設定でも可） |

4. **その他オプション**
   - 生成記事の体裁を調整したい場合は`prompts/`配下のテンプレートを編集します。
   - Tavilyの検索件数や鮮度は`workflow_dispatch`入力（`freshness_days`）で調整できます。

## ワークフロー実行

GitHub Actionsの「Run workflow」から下記パラメータを入力して実行します。

- `topic`: 記事テーマ
- `angle`: 記事で強調したいポイント
- `freshness_days`: 検索対象の新しさ（日数、既定値30）

Actionsのステップ概要:

1. プロンプトテンプレートをレンダリング
2. Claude Code Actionでリサーチブリーフ(JSON)を生成
3. Tavily APIで外部参照ソースを取得
4. Claudeでnote記事ドラフトを作成
5. `scripts/fact_check.py`で参照リンクを検証・補正
6. `NOTE_STATE_B64`が設定されていれば`note-post-mcp save_draft`で下書きを保存
7. 生成物(`data/*.json`, `output/*.md`)をArtifactとして保存

## ローカル検証

- TavilyやClaudeはAPIキーが必要です。環境変数をセットして下記コマンドを順に実行できます。
  ```bash
  export ANTHROPIC_API_KEY=...
  export TAVILY_API_KEY=...
  python scripts/render_prompt.py --template prompts/research_note_article.claude.md --out .cache/research.md --topic "テーマ" --angle "訴求"
  ```
  Claude呼び出しはAction経由を想定しているため、ローカルでは適宜curlやAnthropic SDKなどで置き換えてください。

- `scripts/run_tavily.py`は単体で実行可能です。
  ```bash
  python scripts/run_tavily.py --query "テーマ 訴求" --out data/tavily.json
  ```

- `scripts/fact_check.py`はドラフトMarkdownと調査JSONを入力にして参照リンクを更新します。
  ```bash
  python scripts/fact_check.py --draft output/article.md --research data/tavily.json --out output/article_fact_checked.md
  ```

## 注意事項

- note.comの仕様変更やCAPTCHA発生により自動投稿が失敗する場合があります。ログやPlaywrightのスクリーンショット（必要なら保存先を指定）を確認しながら手動対応してください。
- Claude Code Actionは呼び出し制限があるため、連続稼働時は実行頻度を調整してください。
- Tavily APIの利用上限も考慮し、同様のテーマで再利用する場合はキャッシュを導入するなど節約策を検討してください。

## ライセンス

このリポジトリはMITライセンスを想定しています。必要に応じて各種規約を追加してください。
