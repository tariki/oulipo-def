#!/usr/bin/env bash
# 流用元: oulipo-s-7@b2c3771 scripts/check-deployment.sh
# デプロイした版を、URL だけで確かめる(docs/deploy.md「⑩ 動作を確かめる」)。
# 切り替える前の確認用の URL(タグ candidate)にも、公開 URL にも使える。
#
#   scripts/check-deployment.sh https://candidate---deflit-maker-xxxxx-an.a.run.app
#
# 確かめること(起動確認の /healthz・/readyz は除く。下のコメント):
# - 辞書の読み込み後に変換できる
# - 変換結果がスナップショット(server/tests/snapshot/expected/)と一致する
# - 語義の一覧を引ける
# - 画面に CSP が付く
# - X-Forwarded-For の先頭を偽装しても利用制限を回避できない(DEFLIT_TRUSTED_PROXY_HOPS が正しい)
# イメージの中身(root 以外で動く、要らないものが無い、大きさ)は scripts/smoke-test-image.sh で確かめる。
#
# 最後の確認で /api/v1/meta の利用制限(1分間に120回)を使い切るため、実行後1分間は
# 同じ回線からのアクセスの一部が429になる。
# S+7との違い: スナップショットの形(段の文字数、深さ1・2の文章、深さ0の語)、語義の一覧の確認。
set -euo pipefail

BASE="${1:?使い方: scripts/check-deployment.sh <URL>}"
BASE="${BASE%/}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
READY_TIMEOUT_SECONDS=120
# 画面の補助(/api/v1/meta など)の回数の上限(docs/architecture.md「利用制限」)
META_LIMIT_PER_MINUTE=120
SNAPSHOT_NAME=wagahai

fail() {
  echo "失敗: $*" >&2
  exit 1
}

status_of() {
  curl -s -o /dev/null -w '%{http_code}' "$@"
}

echo "辞書の読み込みを待ちます(最大${READY_TIMEOUT_SECONDS}秒): $BASE"
started=$SECONDS
until [[ "$(status_of "$BASE/api/v1/meta")" == 200 ]]; do
  if ((SECONDS - started > READY_TIMEOUT_SECONDS)); then
    fail "${READY_TIMEOUT_SECONDS}秒たっても /api/v1/meta が200になりません"
  fi
  sleep 1
done
echo "準備ができました($((SECONDS - started))秒)"

# /healthz・/readyz は確かめない(起動確認の専用)。/healthz は Cloud Run では Google の前段の予約のパスで、
# 外からは404になる(/readyz は届く)。startup probe(/readyz)はコンテナに直接届くため、デプロイが成功したことで
# 辞書の読み込みまで終わったと分かる。辞書の準備は上の /api/v1/meta の200でも確かめている

# 標準の文章を変換し、スナップショットの段の文字数・深さ1と2の文章・深さ0の語と比べる。
# 変換のあと、語義の一覧も引く(本文で見出し語を送る POST /api/v1/senses)
python3 -I - "$BASE" "$ROOT" "$SNAPSHOT_NAME" <<'PYTHON' || fail "変換結果がスナップショットと違います"
import json
import sys
import urllib.request
from pathlib import Path

base, root, name = sys.argv[1], Path(sys.argv[2]), sys.argv[3]

# 本文の読み方は deflitbuilder.quality_report.read_standard_text と同じ(冒頭の '#' の行とその後の空行を除く)
lines = (root / "data" / "standard-texts" / f"{name}.txt").read_text(encoding="utf-8").splitlines()
start = 0
while start < len(lines) and lines[start].startswith("#"):
    start += 1
while start < len(lines) and lines[start] == "":
    start += 1
text = "\n".join(lines[start:])

expected = json.loads(
    (root / "server" / "tests" / "snapshot" / "expected" / f"{name}.json").read_text(
        encoding="utf-8"
    )
)


def post(path: str, body: object) -> dict:
    request = urllib.request.Request(
        f"{base}{path}",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


actual = post("/api/v1/transform", {"text": text, "depth": expected["depth"]})
stages = actual["stages"]
words = [
    [s["text"], s.get("lemma"), s["status"]]
    for s in stages[0]["segments"]
    if s.get("type") == "word"
]
checks = {
    "dictionaryVersion": (actual["meta"]["dictionaryVersion"], expected["dictionaryVersion"]),
    "stageChars": ([s["charCount"] for s in stages], expected["stageChars"]),
    "depth1": (stages[1]["text"].split("\n"), expected["depth1"]),
    "depth2": (stages[2]["text"].split("\n"), expected["depth2"]),
    "words": (words, expected["words"]),
}
mismatched = [key for key, (got, want) in checks.items() if got != want]
if mismatched:
    print(f"一致しない項目: {', '.join(mismatched)}", file=sys.stderr)
    sys.exit(1)
print(f"変換結果がスナップショットと一致しました({name}・深さ{expected['depth']}、語 {len(words)} 個)")

lemma = next((w for w in stages[0]["segments"] if w.get("status") == "replaced"), None)
if lemma is None:
    print("置き換えた語がありません", file=sys.stderr)
    sys.exit(1)
senses = post("/api/v1/senses", {"lemma": lemma["lemma"], "pos": lemma["pos"]})
if lemma["synsetId"] not in [s["synsetId"] for s in senses["senses"]]:
    print("語義の一覧に、変換で使った語義がありません", file=sys.stderr)
    sys.exit(1)
print(f"語義の一覧を引けました(「{lemma['lemma']}」、語義 {len(senses['senses'])} 個)")
PYTHON

headers="$(curl -s -D - -o /dev/null "$BASE/")"
grep -qi '^content-type: text/html' <<<"$headers" || fail "/ が HTML ではありません"
grep -qi '^content-security-policy:' <<<"$headers" || fail "/ に Content-Security-Policy がありません"
echo "画面を配信しています"

# X-Forwarded-For の先頭を毎回変えて送る。前段のプロキシが足した値(末尾)を使っていれば、
# すべて同じ接続元として数えられ、上限を超えたところで429になる。偽装した値を使っていると429にならない
echo "接続元の取り方を確かめます(/api/v1/meta に最大$((META_LIMIT_PER_MINUTE + 1))回送ります)"
for ((i = 1; i <= META_LIMIT_PER_MINUTE + 1; i++)); do
  # 文書用のアドレス(198.51.100.0/24)。回数は254回以下なので、毎回違う値になる
  code="$(status_of -H "X-Forwarded-For: 198.51.100.$i" "$BASE/api/v1/meta")"
  if [[ "$code" == 429 ]]; then
    echo "接続元を正しく取れています(${i}回目で429)"
    echo "すべての確認が通りました"
    exit 0
  fi
  [[ "$code" == 200 ]] || fail "/api/v1/meta が ${code} を返しました(${i}回目)"
done
fail "X-Forwarded-For の先頭を偽装すると利用制限を回避できます(DEFLIT_TRUSTED_PROXY_HOPS を確かめてください)"
