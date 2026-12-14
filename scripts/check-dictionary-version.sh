#!/usr/bin/env bash
# 辞書のバージョンの上げ忘れと、品質の基準値のファイルの不正な更新を見つける。
# 内容は docs/development-guidelines.md「辞書のバージョンの上げ忘れの検出」「品質の基準値の更新」。
# scripts/check.sh と .github/workflows/ci.yml から使う。
#
# - 比べる基準は BASE_REF(既定は origin/main)。基準からの変更(git diff BASE_REF...HEAD)を見る。
#   手元(GITHUB_ACTIONS が無いとき)では、まだコミットしていない変更と新しいファイルも含める
# - バージョンを上げずに通すには、プルリクエストの本文(CI)か環境変数 SKIP_DICT_VERSION(手元)に
#   [skip-dict-version: 理由] を書く。CIは実行のきっかけになったときの本文を読むため、本文を直した後は
#   コミットを積んで(空のコミットでもよい)プッシュし直す
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

BASE_REF="${BASE_REF:-origin/main}"
VERSION_FILE="server/src/deflitbuilder/version.py"
BASELINE_FILE="data/reports/quality-baseline.json"
SKIP_PATTERN='\[skip-dict-version: [^]]+\]'

# docs/repository-structure.md「辞書のバージョンを上げる条件」の表のファイル・データ。
# 表を変えたら、同じプルリクエストでこの配列も直す。
# 依存関係(SudachiPy・SudachiDict-core の版)は server/uv.lock の中の版で見る(下の sudachi_versions)
CONDITION_FILES=(
  # 語の抽出の規則
  server/src/deflit/services/word_extractor.py
  server/src/deflit/services/noun_matcher.py
  server/src/deflit/services/formal_nouns.py
  # 活用の規則
  server/src/deflit/services/form_classifier.py
  server/src/deflit/services/ending_classifier.py
  server/src/deflit/services/sudachi_names.py
  server/src/deflit/services/conjugation_table.py
  server/src/deflit/services/inflector.py
  # 段の展開とレスポンス
  server/src/deflit/services/stage_expander.py
  server/src/deflit/services/response_builder.py
  # 語義の選び方
  server/src/deflit/services/sense_selector.py
  server/src/deflitbuilder/sense_ranker.py
  server/src/deflitbuilder/excluded_lemma_filter.py
  # 定義文の加工
  server/src/deflitbuilder/definition_analyzer.py
  # 元データの読み込みと番号
  server/src/deflitbuilder/wordnet_reader.py
  server/src/deflitbuilder/lemma_indexer.py
  # 辞書の形式
  server/src/deflit/repositories/dictionary_schema.py
  # データ
  data/excluded-lemmas.txt
  data/wnjpn.db.sha256
)

if ! git rev-parse --verify --quiet "${BASE_REF}^{commit}" >/dev/null; then
  echo "注意: 基準 ${BASE_REF} が無いため、辞書のバージョンの検査を飛ばします(git fetch で取得できます)" >&2
  exit 0
fi

IS_LOCAL=0
if [[ -z "${GITHUB_ACTIONS:-}" ]]; then
  IS_LOCAL=1
fi

changed_files="$(git diff --name-only "${BASE_REF}...HEAD")"
if ((IS_LOCAL == 1)); then
  changed_files+=$'\n'"$(git diff --name-only HEAD)"
  changed_files+=$'\n'"$(git ls-files --others --exclude-standard)"
fi

# server/uv.lock から、SudachiPy・SudachiDict-core の版を「名前=版」の行で出す
extract_sudachi_versions() {
  awk '/^name = "sudachi(py|dict-core)"$/ { name = $3; getline; print name "=" $3 }'
}

# 指定した版(WORKTREE なら作業中のファイル)の SudachiPy・SudachiDict-core の版
sudachi_versions() {
  if [[ "$1" == WORKTREE ]]; then
    extract_sudachi_versions <server/uv.lock 2>/dev/null || true
  else
    git show "$1:server/uv.lock" 2>/dev/null | extract_sudachi_versions || true
  fi
}

HEAD_SIDE=HEAD
if ((IS_LOCAL == 1)); then
  HEAD_SIDE=WORKTREE
fi

is_changed() {
  grep -Fxq -- "$1" <<<"$changed_files"
}

# プルリクエストの本文(CI)か SKIP_DICT_VERSION(手元)に、バージョンを上げない理由があるか
has_skip_marker() {
  if [[ "${SKIP_DICT_VERSION:-}" =~ $SKIP_PATTERN ]]; then
    return 0
  fi
  if [[ -n "${GITHUB_EVENT_PATH:-}" && -f "$GITHUB_EVENT_PATH" ]]; then
    # 本文はシェルに埋め込まず、jq で取り出して照合する
    local body
    body="$(jq -r '.pull_request.body // ""' "$GITHUB_EVENT_PATH")"
    if [[ "$body" =~ $SKIP_PATTERN ]]; then
      return 0
    fi
  fi
  return 1
}

current_branch() {
  if [[ -n "${GITHUB_HEAD_REF:-}" ]]; then
    echo "$GITHUB_HEAD_REF"
  else
    git branch --show-current
  fi
}

failed=0

# 1. 辞書のバージョンの上げ忘れ
touched=()
for file in "${CONDITION_FILES[@]}"; do
  if is_changed "$file"; then
    touched+=("$file")
  fi
done
if [[ "$(sudachi_versions "$BASE_REF")" != "$(sudachi_versions "$HEAD_SIDE")" ]]; then
  touched+=("server/uv.lock(SudachiPy・SudachiDict-core の版)")
fi

if ((${#touched[@]} > 0)) && ! is_changed "$VERSION_FILE"; then
  if has_skip_marker; then
    echo "辞書のバージョンを上げる条件のファイルを変えていますが、[skip-dict-version: …] があるため通します"
  else
    echo "::error::辞書のバージョンを上げる条件のファイルを変えたのに、${VERSION_FILE} が変わっていません。"
    printf '  - %s\n' "${touched[@]}"
    echo "DICTIONARY_VERSION と BUILT_AT を上げてください(docs/development-guidelines.md「変換用辞書を変えるときの手順」)。"
    echo "変換結果が変わらない整理なら、プルリクエストの本文(手元では SKIP_DICT_VERSION)に"
    echo "[skip-dict-version: 理由] を書いてください。CIでは、本文を直した後にコミットを積んでプッシュし直してください"
    echo "(再実行では、直す前の本文が使われます)。"
    failed=1
  fi
fi

# 2. 品質の基準値のファイルは dict/baseline-* のブランチでだけ変える
if is_changed "$BASELINE_FILE"; then
  branch="$(current_branch)"
  if [[ "$branch" != dict/baseline-* ]]; then
    echo "::error::${BASELINE_FILE} は dict/baseline-* のブランチでだけ変えられます(今のブランチ: ${branch:-不明})。"
    echo "docs/development-guidelines.md「品質の基準値の更新」を参照してください。"
    failed=1
  fi
fi

if ((failed == 0)); then
  echo "辞書のバージョンの検査: 問題ありません"
fi
exit "$failed"
