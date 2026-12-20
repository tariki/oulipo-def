# 流用元: oulipo-s-7@b2c3771 server/src/s7builder/__main__.py
"""辞書ビルダーのコマンド。

    uv run --directory server python -m deflitbuilder build
    uv run --directory server python -m deflitbuilder quality

パスを省くと、リポジトリ直下を基準にした既定のパスを使う。
"""

import argparse
import json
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
from deflit.domain.errors import DictionaryIntegrityError
from deflit.logging_config import configure_logging, log_app, log_error
from deflitbuilder.build_report import write_build_report
from deflitbuilder.dictionary_builder import DictionaryBuilder
from deflitbuilder.errors import BuildError
from deflitbuilder.quality_report import (
    QualityReporter,
    count_compared,
    find_drops,
    write_quality_report,
)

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
    if args.command == "quality":
        try:
            _quality(args)
        except (DictionaryIntegrityError, sqlite3.Error, OSError, ValueError) as error:
            log_error("品質の報告を作れませんでした", error)
            sys.stderr.write(f"品質の報告を作れませんでした: {error}\n")
            return 1
        return 0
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
    quality = commands.add_parser(
        "quality",
        help="標準の文章で置換率と合わせ損ない率を測り、品質の報告を作る(基準値から悪くなった値を知らせる)",
    )
    for name, default, help_text in [
        ("--dictionary", "data/build/deflit-dict.sqlite", "変換用辞書"),
        ("--texts", "data/standard-texts", "標準の文章のディレクトリ"),
        ("--output", "data/reports/quality-report.json", "品質の報告の出力先"),
        ("--baseline", "data/reports/quality-baseline.json", "品質の基準値(無ければ比べない)"),
    ]:
        quality.add_argument(name, type=_resolve, default=_resolve(default), help=help_text)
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
        sudachipy_version=version("sudachipy"),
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


def _quality(args: argparse.Namespace) -> None:
    dictionary: Path = args.dictionary
    if not dictionary.is_file():
        raise OSError(f"変換用辞書がありません: {dictionary}(先に build を実行してください)")
    texts: Path = args.texts
    if not any(texts.glob("*.txt")):
        raise OSError(f"標準の文章がありません: {texts}")
    report_path: Path = args.output
    _check_writable(report_path)
    log_app("品質の報告を作ります")
    report = QualityReporter().report(dictionary, texts)
    write_quality_report(report, report_path)
    for text in report.texts:
        log_app(
            "深さ1の置換率と合わせ損ない率",
            text=text.name,
            replaced_rate=text.first_stage.replaced_rate,
            cannot_inflect_rate=text.first_stage.cannot_inflect_rate,
        )
    baseline_path: Path = args.baseline
    if not baseline_path.is_file():
        log_app("品質の基準値が無いため、比べません", path=str(baseline_path))
        return
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    if not isinstance(baseline, dict):
        raise ValueError(f"品質の基準値の形が違います: {baseline_path}")
    if count_compared(report, baseline) == 0:
        # 基準値の形やキー名の誤りで、比較が黙って無効になるのを防ぐ
        log_app(
            "品質の基準値と比べられた文章がありません。基準値の形を確かめてください",
            severity="WARNING",
        )
    # 基準値から悪くなっても失敗にはしない。辞書を変えるプルリクエストで理由を説明する
    for change in find_drops(report, baseline):
        log_app(change, severity="WARNING")


if __name__ == "__main__":
    sys.exit(main())
