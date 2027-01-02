# apple-pim-mcp

[![test](https://github.com/fromyuma712-eng/apple-pim-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/fromyuma712-eng/apple-pim-mcp/actions/workflows/test.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![platform: macOS](https://img.shields.io/badge/platform-macOS-lightgrey.svg)

日本語 | [English](README.en.md)

macOS の「リマインダー」と「メモ」を、MCP（Model Context Protocol）対応の AI クライアント（Claude Code など）から読み書きするためのローカル MCP サーバー。1ファイル・Python 標準ライブラリのみで、通信は標準入出力（stdio）だけを使う。

## 道具（8つ）

| 名前 | すること |
|---|---|
| `reminders_list_lists` | リストの一覧（未完了件数つき） |
| `reminders_list` | リマインダーの取得（既定は未完了のみ） |
| `reminders_add` | 追加（期限は ISO 8601、優先度つき） |
| `reminders_complete` | 完了／未完了に戻す |
| `notes_list_folders` | メモのアカウント・フォルダ一覧 |
| `notes_search` | タイトル・本文の検索（更新日の新しい順） |
| `notes_read` | 本文をプレーンテキストで取得 |
| `notes_create` | 新規作成（簡易 Markdown 可） |

## 設計の判断

- **削除の操作は意図的に持たない。** AI が誤って消すと戻せないため、消すのは人が各アプリで行う。
- アプリの操作は JXA（`osascript -l JavaScript`）で行い、引数は **JSON の文字列として渡し、スクリプトの本文に埋め込まない**（注入を防ぐ）。
- 依存を持たない（`/usr/bin/python3` の標準ライブラリのみ）。

## 使い方

MCP クライアントの設定（`mcpServers`）に次を加える。パスは置いた場所に合わせる。

```json
{
  "mcpServers": {
    "apple-pim": {
      "command": "/usr/bin/python3",
      "args": ["/path/to/apple_pim_mcp.py"]
    }
  }
}
```

初回の操作で macOS が「リマインダー」「メモ」の操作の許可を求める。許可しないと各道具はエラーを返す。

## 確認

作者の Mac（macOS）で8つの道具すべてを実機で試した。CI（GitHub Actions）では構文検査のみを行う（リマインダーとメモは CI の環境に無いため）。

## 貢献

不具合の報告と提案は [CONTRIBUTING.md](CONTRIBUTING.md)、脆弱性の報告は [SECURITY.md](SECURITY.md) を見てください。変更の経緯は [CHANGELOG.md](CHANGELOG.md) にあります。

## AI の使用について

コードは Claude（Anthropic）に書かせた。作者は、扱うアプリと道具の範囲、削除を持たない方針を決め、実機で確かめた。

## ライセンス

MIT License（[LICENSE](LICENSE)）
