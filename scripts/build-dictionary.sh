#!/usr/bin/env bash
# 流用元: oulipo-s-7@b2c3771 scripts/build-dictionary.sh
# 変換用辞書(data/build/deflit-dict.sqlite)と、ビルドの報告(data/reports/build-report.json)を作る。
# 品質の報告(data/reports/quality-report.json)は、品質の報告の作業で足す(S+7との違い)。
# 先に scripts/fetch-wordnet.sh で日本語WordNetを取得しておく。引数は deflitbuilder build に渡す。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

uv run --locked --directory "$ROOT/server" python -m deflitbuilder build "$@"
