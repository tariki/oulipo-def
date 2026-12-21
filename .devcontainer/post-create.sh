#!/usr/bin/env bash
# Dev Containerを作ったときに1回だけ実行する
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# Claude Codeはfeatureがrootとして入れるため、vscodeから自動更新できるように持ち主を変える
NPM_PREFIX="$(npm -g config get prefix)"
if [ -d "$NPM_PREFIX/lib/node_modules/@anthropic-ai" ]; then
  sudo chown -R "$(id -un):nvm" "$NPM_PREFIX/lib/node_modules/@anthropic-ai"
fi

sudo apt-get update
sudo apt-get install -y --no-install-recommends shellcheck

# 依存関係の定義ファイルがあるときだけインストールする(server/ と web/ のどちらかが無い状態でも
# 失敗しないように。docs/repository-structure.md「.devcontainer/」)
if [ -f "$ROOT/server/pyproject.toml" ]; then
  uv sync --locked --directory "$ROOT/server"
fi
if [ -f "$ROOT/web/package-lock.json" ]; then
  npm ci --prefix "$ROOT/web"
  # E2Eの設定を入れるまでは e2e:install が無いため、あるときだけ実行する
  npm run e2e:install --prefix "$ROOT/web" --if-present
fi
