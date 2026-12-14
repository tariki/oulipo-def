#!/usr/bin/env bash
# 流用元: oulipo-s-7@b2c3771 scripts/check.sh
# プルリクエストを出す前の確認をまとめて実行する。最初の失敗で止まる。
# docs/development-guidelines.md「scripts/check.sh が実行するコマンド」の一覧と同じ順。
# 順を変えるときは、その一覧も同じプルリクエストで直す。ci.yml も同じコマンドを、ジョブに分けて実行する。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

step() {
  printf '\n==> %s\n' "$1"
}

# --locked: uv.lock が pyproject.toml と合っていなければ、書き換えずに失敗する(CIの uv sync --locked と同じ)
py() {
  uv run --locked --directory "$ROOT/server" "$@"
}

web() {
  npm --prefix "$ROOT/web" run --silent "$@"
}

step "1. Python: ruff check・ruff format --check"
py ruff check .
py ruff format --check .
step "2. Python: tools/analysis・scripts の ruff check・ruff format --check"
py ruff check ../tools/analysis ../scripts
py ruff format --check ../tools/analysis ../scripts
step "3. Python: mypy"
py mypy
step "4. Python: lint-imports"
py lint-imports
step "5. Python: pytest(カバレッジ 全体80%以上)"
py pytest --cov --cov-report= --cov-fail-under=80
step "6. Python: カバレッジ services/・domain/・deflitbuilder/ それぞれ90%以上"
py coverage report --include='src/deflit/services/*' --fail-under=90
py coverage report --include='src/deflit/domain/*' --fail-under=90
py coverage report --include='src/deflitbuilder/*' --fail-under=90

step "7. 辞書のバージョンの上げ忘れ"
"$ROOT/scripts/check-dictionary-version.sh"

step "8. 画面: lint・format:check・typecheck"
web lint
web format:check
web typecheck
step "9. 画面: test(カバレッジ 行80%以上)"
web coverage
step "10. 画面: build"
web build

step "11. シェルスクリプト: ShellCheck"
shellcheck "$ROOT"/scripts/*.sh "$ROOT"/.devcontainer/*.sh

printf '\nすべての確認が通りました。\n'
