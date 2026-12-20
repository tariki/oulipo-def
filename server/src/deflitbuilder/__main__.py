# 流用元: oulipo-s-7@b2c3771 server/src/s7builder/__main__.py
"""辞書ビルダーのコマンド。

    uv run --directory server python -m deflitbuilder build

パスを省くと、リポジトリ直下を基準にした既定のパスを使う。S+7との違い: 品質の報告(quality)は、
変換処理を作る作業で足す。
"""

import argparse
import os
import sqlite3
import sys
import time
from collections.abc import Callable, Sequence
from importlib.metadata import version
from pathlib import Path
from typing import Final

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.adapters.tokenizer import Tokenizer
from deflit.logging_config import configure_logging, log_app, log_error
from deflitbuilder.build_report import write_build_report
from deflitbuilder.dictionary_builder import DictionaryBuilder
from deflitbuilder.errors import BuildError

# server/src/deflitbuilder/__main__.py から4段上がリポジトリ直下(辞書ビルダーは config.py を
# 使わないため、ここで求める)
REPO_ROOT: Final = Path(__file__).resolve().parents[3]


def main(
    argv: Sequence[str] | None = None,
    tokenizer_factory: Callable[[], Tokenizer] = SudachiTokenizer,
) -> int:
    """コマンドを実行する。

    Args:
        argv: コマンドライン引数(省くと sys.argv)。
        tokenizer_factory: 定義文の解析に使う Tokenizer を作る関数(テストで差し替える)。

    Returns:
        終了コード。失敗したら1。
    """
    args = _parse_args(argv)
    configure_logging("text", "INFO")
    try:
        _build(args, tokenizer_factory)
    # SQLiteやファイルの書き込みの失敗も、トレースバックではなく理由の1行で終える。
    # 理由には件数・パス・概念IDだけが入る(見出し語と定義文は入れない)
    except (BuildError, sqlite3.Error, OSError) as error:
        log_error("辞書のビルドに失敗しました", error)
        sys.stderr.write(f"辞書のビルドに失敗しました: {error}\n")
        return 1
    return 0


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m deflitbuilder", description="変換用辞書を作る")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="日本語WordNetから変換用辞書とビルドの報告を作る")
    for name, default, help_text in [
        ("--wordnet", "data/source/wnjpn.db", "日本語WordNet 1.1"),
        ("--excluded", "data/excluded-lemmas.txt", "置換先から除外する語のリスト"),
        ("--license", "licenses/wordnet-ja.txt", "日本語WordNetのライセンス文"),
        ("--output", "data/build/deflit-dict.sqlite", "変換用辞書の出力先"),
        ("--report", "data/reports/build-report.json", "ビルドの報告の出力先"),
    ]:
        build.add_argument(name, type=_resolve, default=_resolve(default), help=help_text)
    return parser.parse_args(argv)


def _resolve(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else REPO_ROOT / path


def _build(args: argparse.Namespace, tokenizer_factory: Callable[[], Tokenizer]) -> None:
    license_path: Path = args.license
    if not license_path.is_file():
        raise BuildError(f"日本語WordNetのライセンス文がありません: {license_path}")
    report_path: Path = args.report
    # 辞書を書いた後に報告を書けないと、新しい辞書と古い報告の組が残る。先に書けるかを確かめる
    _check_writable(report_path)
    log_app("辞書のビルドを始めます")
    started = time.perf_counter()
    builder = DictionaryBuilder(
        tokenizer=tokenizer_factory(),
        sudachidict_version=f"core-{version('sudachidict-core')}",
        wordnet_license=license_path.read_text(encoding="utf-8"),
    )
    report = builder.build(args.wordnet, args.excluded, args.output)
    write_build_report(report, report_path)
    meta = report.meta
    log_app(
        "辞書のビルドが終わりました",
        dictionary_version=meta.dictionary_version,
        lemma_count=meta.lemma_count,
        synset_count=meta.synset_count,
        no_usable_sense_lemma_count=report.no_usable_sense_lemma_count,
        duration_seconds=round(time.perf_counter() - started, 1),
    )


def _check_writable(path: Path) -> None:
    if path.is_dir():
        raise BuildError(f"ビルドの報告の出力先がディレクトリです: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if not os.access(path.parent, os.W_OK):
        raise BuildError(f"ビルドの報告の出力先に書けません: {path.parent}")


if __name__ == "__main__":
    sys.exit(main())
