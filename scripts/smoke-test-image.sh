#!/usr/bin/env bash
# 流用元: oulipo-s-7@b2c3771 scripts/smoke-test-image.sh
# Dockerのイメージを起動し、そのまま公開できる状態かを確かめる。
# CI(.github/workflows/docker.yml)と、Dockerのある手元(ホスト側)で使う。
#
#   docker build -t deflit-maker .
#   scripts/smoke-test-image.sh deflit-maker
#
# 確かめること: PORT で待ち受けを変えられる、辞書の読み込み後に /readyz が200になり変換できる、画面に CSP が付く、
# root 以外で動く、実行に要らないもの(日本語WordNet・Node.js・辞書ビルダー・uv)が入っていない、
# イメージが1GB以下(docs/architecture.md「コンテナのビルド」「性能の目標」)。
set -euo pipefail

IMAGE="${1:?使い方: scripts/smoke-test-image.sh <イメージ>}"
HOST_PORT="${SMOKE_TEST_PORT:-18080}"
# ホスティング先が渡す PORT を、既定(8000)と違う値にして確かめる
CONTAINER_PORT=8080
BASE="http://localhost:$HOST_PORT"
READY_TIMEOUT_SECONDS=120
MAX_IMAGE_BYTES=$((1024 * 1024 * 1024))

fail() {
  echo "失敗: $*" >&2
  exit 1
}

# --rm を付けない(起動に失敗して止まったコンテナのログを、後で出せるように。S+7との違い)
container="$(docker run --detach -e PORT="$CONTAINER_PORT" -p "$HOST_PORT:$CONTAINER_PORT" "$IMAGE")"
cleanup() {
  local status=$?
  if [[ $status -ne 0 ]]; then
    echo "--- コンテナのログ ---" >&2
    docker logs "$container" >&2 || true
  fi
  docker rm --force "$container" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "辞書の読み込みを待ちます(最大${READY_TIMEOUT_SECONDS}秒)"
started=$SECONDS
# 起動確認(Cloud Run の startup probe)と同じ /readyz を待つ。コンテナが止まったらすぐに失敗にする
until [[ "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/readyz")" == 200 ]]; do
  [[ "$(docker inspect --format '{{.State.Running}}' "$container")" == true ]] ||
    fail "コンテナが止まりました"
  if ((SECONDS - started > READY_TIMEOUT_SECONDS)); then
    fail "${READY_TIMEOUT_SECONDS}秒たっても /readyz が200になりません"
  fi
  sleep 1
done
echo "準備ができました($((SECONDS - started))秒)"

[[ "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/healthz")" == 200 ]] ||
  fail "/healthz が200ではありません"
# 辞書の読み込み後は、辞書を使う API も200
[[ "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/api/v1/meta")" == 200 ]] ||
  fail "/api/v1/meta が200ではありません"

# 置き換えた語の数と、作れた深さ(深さ2まで作れること)
body="$(curl -s --fail-with-body -X POST "$BASE/api/v1/transform" \
  -H 'Content-Type: application/json' \
  -d '{"text":"吾輩は猫である。名前はまだ無い。","depth":2}')" ||
  fail "/api/v1/transform が失敗しました: $body"
read -r replaced reached < <(python3 -c \
  'import json, sys; m = json.load(sys.stdin)["meta"]; print(m["firstStage"]["replacedCount"], m["reachedDepth"])' \
  <<<"$body")
((replaced > 0)) || fail "変換で語が置き換わりません(replacedCount=$replaced)"
((reached == 2)) || fail "深さ2まで作れません(reachedDepth=$reached)"
echo "変換できました(置き換えた語: $replaced、作れた深さ: $reached)"

headers="$(curl -s -D - -o /dev/null "$BASE/")"
grep -qi '^content-type: text/html' <<<"$headers" || fail "/ が HTML ではありません"
grep -qi '^content-security-policy:' <<<"$headers" || fail "/ に Content-Security-Policy がありません"
echo "画面を配信しています"

[[ "$(docker exec "$container" id -u)" != 0 ]] || fail "root で動いています"

# shellcheck disable=SC2016 # 変数はコンテナの中のシェルで展開する
leftovers="$(docker exec "$container" sh -c '
  for path in /app/data/source/wnjpn.db /app/server/src/deflitbuilder; do
    [ -e "$path" ] && echo "$path"
  done
  for command in node npm uv; do
    command -v "$command"
  done
  # 開発用の依存関係(uv sync --no-dev が外れていないか)
  for module in pytest mypy ruff; do
    python -c "import $module" 2>/dev/null && echo "python: $module"
  done
  [ -e /app/server/tests ] && echo /app/server/tests
  true
')"
[[ -z "$leftovers" ]] || fail "実行に要らないものが入っています: $leftovers"

size="$(docker image inspect --format '{{.Size}}' "$IMAGE")"
((size <= MAX_IMAGE_BYTES)) || fail "イメージが1GBを超えています($size バイト)"
echo "イメージのサイズ: $((size / 1024 / 1024))MB"

echo "すべての確認が通りました"
