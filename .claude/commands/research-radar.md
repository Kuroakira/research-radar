---
description: 最新の研究・技術記事をRSSから取得し、要約付きのideasドキュメントを生成
---

Research Radar: 最新の研究・技術記事を取得して要約ドキュメントを生成します。

## 手順

1. まず記事取得スクリプトを実行してください：
   ```
   /Users/akirashirahama/workspace/research-radar/.venv/bin/python3 /Users/akirashirahama/workspace/research-radar/scripts/fetch_articles.py
   ```

2. JSONの `articles` 配列が空の場合は「新しい記事は見つかりませんでした」と報告して終了してください。

3. `errors` 配列にエラーがある場合はユーザーに報告してください。

4. 取得した各記事について、`content` フィールドを元に300文字程度の日本語要約を作成してください。HTMLタグは除去して内容だけを要約してください。

5. JSONの `output_path` フィールドに出力先のファイルパスが含まれています。そのパスに以下のMarkdownテンプレートで出力してください（ディレクトリがなければ作成）：

```markdown
# Research Radar - {今日の日付}

> 自動取得・要約された最新の研究・技術記事

{ソースごとにグループ化}

## {ソース名}

### [{記事タイトル}]({URL})
- **公開日**: {日付}
- **要約**: {300文字程度の日本語要約}

---
```

6. 完了後、ソースごとの取得件数サマリーを表示してください。
