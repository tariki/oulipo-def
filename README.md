# 定義文学メーカー

文章の中の語(名詞・動詞・形容詞)を、日本語WordNetの定義文に置き換えるWebアプリです。置き換えた定義文の中の語をさらに置き換え、深さ1〜5の段として並べて見せます。ウリポ(Oulipo)の「定義文学(Littérature définitionnelle)」の手法を、日本語の文章で試せるようにしたものです。

> **開発中です。** まだ公開していません。何を作るかは [`docs/product-requirements.md`](docs/product-requirements.md) にあります。

[S+7メーカー](https://github.com/tariki/oulipo-s-7) の仕組み(辞書のビルド、名詞の抽出、画面の部品など)を流用しています。

## 開発環境

[Dev Container](https://containers.dev/) で開きます(`.devcontainer/`)。作成時に `post-create.sh` が ShellCheck と、Python・画面の依存関係を入れます。

```bash
# 依存関係を入れる(Dev Containerでは自動)
uv sync --directory server
npm ci --prefix web

# プルリクエストを出す前の確認(リント、型チェック、依存の向き、テストとカバレッジ、画面のビルド、ShellCheck)
scripts/check.sh
```

| 目的 | コマンド |
|------|---------|
| Pythonのテスト | `uv run --directory server pytest` |
| 画面のテスト | `npm test --prefix web` |
| 画面の開発サーバー | `npm run dev --prefix web` |
| 依存関係のライセンス一覧を作り直す | `scripts/generate-licenses.sh` |

開発の進め方と規約は [`docs/development-guidelines.md`](docs/development-guidelines.md)、ディレクトリの構成は [`docs/repository-structure.md`](docs/repository-structure.md) にあります。

## ライセンスとクレジット

- このアプリのコード: [MIT License](LICENSE)
- 辞書: [日本語WordNet](https://bond-lab.github.io/wnja/)(ライセンスは [`licenses/wordnet-ja.txt`](licenses/wordnet-ja.txt))
- 形態素解析: [SudachiPy](https://github.com/WorksApplications/sudachi.rs)・[SudachiDict](https://github.com/WorksApplications/SudachiDict)(Apache License 2.0。[`licenses/`](licenses/))
- 依存ライブラリのライセンス: [`licenses/generated/`](licenses/generated/)
