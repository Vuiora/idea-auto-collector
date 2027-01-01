# Idea Auto Collector

**Languages:** [English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)

Idea Auto Collector は、アイデアに関連する公開 GitHub リポジトリと研究論文を見つけます。ローカルのカンバンボードでコミット、リリース、Crossref レコードの変更と、自分の調査判断を追跡できます。

[45 秒の動画を見る](https://vuiora.github.io/idea-auto-collector/) · [カンバンデモ](https://vuiora.github.io/idea-auto-collector/demo/) · [ユーザーガイド](idea_collector/static/usage.html) · [手動セットアップ](#手動セットアップ) · [関連論文を追跡](#関連論文を追跡) · [スクリーンショット](#スクリーンショット)

## 主な機能

- GitHub の公開プロジェクトと Crossref の研究論文を検索。
- ローカルのカンバンボードでアイデア、プロジェクト、論文を管理。
- コミット、リリース、論文メタデータ、引用の変化を追跡。
- オプションの RepoSim4Py によるローカルランキング。
- OpenRouter または OpenAI による任意のモデル収集と機能比較。
- デスクトップトレイ、ネイティブウィンドウ、GitHub Actions ビルドを提供。

## GPT で始める

追跡するプロジェクトを開き、ローカルファイルとターミナルにアクセスできる GPT コーディングアシスタントに英語のプロンプトを貼り付けます。

ダッシュボードは英語で開きます。ヘッダーの言語セレクターで 9 言語から選択できます。選択はブラウザーに保存されます。

### 手動セットアップ

Python 3.10 以降が必要です。基本アプリケーションにサードパーティの実行時依存関係はありません。

## 手動セットアップ

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

ブラウザーが開かない場合は [http://127.0.0.1:8766/](http://127.0.0.1:8766/) にアクセスします。

## コマンド

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --collect --rounds 1
python -m idea_collector --daily
```

## スクリーンショット

All screenshot captions and alternative text are intentionally kept in English. Screenshot content is fictional and uses simulated activity and model responses.

![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png)

![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png)

## テスト

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## コミュニティとライセンス

プロジェクトは [Apache-2.0](LICENSE) ライセンスです。
