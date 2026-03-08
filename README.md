# Research Radar

Claude Code plugin that fetches latest articles from configured RSS sources and generates a Markdown summary document with Japanese summaries.

## Setup

```bash
cd /Users/akirashirahama/workspace/research-radar
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Install as Claude Code command

コマンドファイルを `~/.claude/commands/` にコピーします：

```bash
cp .claude/commands/research-radar.md ~/.claude/commands/research-radar.md
```

これにより、どのプロジェクトからでも `/research-radar` が使えるようになります。

## Configure

`config.yaml` を編集してRSSソースやキーワードを設定します。

```yaml
sources:
  - name: "Reddit - r/programming"
    type: rss
    url: "https://www.reddit.com/r/programming/.rss"
    keywords: ["software architecture", "distributed systems"]  # 空配列なら全記事取得

  - name: "Communications of the ACM"
    type: rss
    url: "https://cacm.acm.org/feed/"
    keywords: []  # 全記事取得
```

- `keywords: []` → 全記事を取得
- `keywords: ["AI", "LLM"]` → タイトルまたは本文にキーワードを含む記事のみ
- `search_window_days` → 検索対象の日数（デフォルト: 7日）

## Usage

### Claude Code から（推奨）

```
/research-radar
```

どのプロジェクトでも実行可能。記事の取得→要約→Markdown出力まで自動で行います。
出力先: `output/ideas-{日付}.md`

### スタンドアロン

```bash
.venv/bin/python3 scripts/fetch_articles.py          # 取得してJSON出力
.venv/bin/python3 scripts/fetch_articles.py --reset   # 重複キャッシュをリセットして取得
```

## Deduplication

取得済みの記事URLは `.last_fetch.json` に保存され、次回以降は重複して取得されません。
キャッシュをリセットするには `--reset` フラグを使ってください。
