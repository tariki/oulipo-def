#!/usr/bin/env bash
# 流用元: oulipo-s-7@b2c3771 scripts/dev.sh
# 開発時に、サーバー(Uvicorn、http://localhost:8000)と画面(Vite、http://localhost:5173)を同時に起動する。
# どちらかが終わったら、もう一方も止める。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# 画面の開発サーバーが /api をこのポートへ中継する(web/vite.config.ts)ため、ポートは固定する
API_PORT=8000

# .env があればサーバーに渡す。サーバー自身は .env を読まない
env_args=()
if [[ -f "$ROOT/.env" ]]; then
  env_args=(--env-file "$ROOT/.env")
fi

# 変換用辞書の既定の場所(DEFLIT_DICTIONARY_PATH の既定)は、サーバーの作業ディレクトリ(server/)から
# 見た相対パスになり見つからないため、リポジトリの辞書の絶対パスを渡す。環境変数か .env で指定して
# いれば、そちらを使う(uv run は、すでにある環境変数を .env で上書きしないため、.env にあるときは渡さない)
if [[ -z "${DEFLIT_DICTIONARY_PATH:-}" ]] \
  && ! grep -qs '^DEFLIT_DICTIONARY_PATH=' "$ROOT/.env"; then
  export DEFLIT_DICTIONARY_PATH="$ROOT/data/build/deflit-dict.sqlite"
fi

# npm は子プロセス(vite)にシグナルを渡さないため、同じプロセスグループをまとめて止める
cleanup() {
  trap - EXIT INT TERM
  kill 0 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# --no-proxy-headers: 接続元はアプリが決める(Dockerfile の CMD と同じ。Uvicorn の既定は 127.0.0.1 からの
# 接続で X-Forwarded-For の先頭を接続元に書き換えるため止める)
uv run --directory "$ROOT/server" "${env_args[@]}" \
  uvicorn --factory deflit.app:create_app \
  --host 0.0.0.0 --port "$API_PORT" --no-access-log --no-proxy-headers \
  --reload --reload-dir "$ROOT/server/src" &

npm --prefix "$ROOT/web" run dev -- --host 0.0.0.0 &

# どちらかが終わるまで待つ
wait -n
