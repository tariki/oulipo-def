# 流用元: oulipo-s-7@b2c3771 server/src/s7builder/build_report.py
"""ビルドの報告(data/reports/build-report.json)。

機能設計書「DictionaryBuilder」の BuildReport。辞書を変えたときの影響を差分で確かめるため、
コミットする。毎回変わる値(時刻など)は入れない。
"""

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Final

from deflit.domain.dictionary import DictionaryMeta, EndingClass, Sense
from deflit.domain.token import WordPos
from deflitbuilder.errors import BuildError

# 自動で選べる語義が無い見出し語の割合の上限(PRDの「公開の条件」)。超えたらビルドを失敗させる
MAX_NO_USABLE_SENSE_RATIO: Final = 0.01
# 割合を報告に書くときの小数の桁数(差分を読みやすくするため)
_RATIO_DIGITS: Final = 6


@dataclass(frozen=True, slots=True)
class SenseStats:
    """語義の auto_selectable の集計。

    Attributes:
        non_auto_selectable_sense_count: 自動で選ばない語義の数。
        no_usable_sense_lemma_count: 自動で選べる語義が1つも無い見出し語の数。
        lemma_count: 語義を持つ見出し語の数(割合の分母)。
    """

    non_auto_selectable_sense_count: int
    no_usable_sense_lemma_count: int
    lemma_count: int

    @property
    def no_usable_sense_lemma_ratio(self) -> float:
        """自動で選べる語義が無い見出し語の割合(報告用に小数6桁で丸める)。語義が無ければ0。"""
        if not self.lemma_count:
            return 0.0
        return round(self.no_usable_sense_lemma_count / self.lemma_count, _RATIO_DIGITS)


@dataclass(frozen=True, slots=True)
class BuildReport:
    """ビルドの報告。

    Attributes:
        meta: 変換用辞書のメタ情報。
        excluded_list_size: 置換先から除外する語のリストの語数。
        non_auto_selectable_sense_count: 自動で選ばない語義の数。
        no_usable_sense_lemma_count: 自動で選べる語義が1つも無い見出し語の数。
        no_usable_sense_lemma_ratio: その割合。1%を超えたらビルドを失敗させる。
        empty_definition_count: 括弧書きを除いて空になった定義文の数。
        ending_class_counts: 品詞ごとの、定義文の末尾の種類の数。
        parenthetical_removed_count: 末尾の括弧書きを除いた定義文の数。
        sudachipy_version: 定義文の解析に使った SudachiPy の版(SudachiDict-core の版は
            meta.sudachidict_version)。
        wordnet_sha256: 元データ(wnjpn.db)のSHA-256。
    """

    meta: DictionaryMeta
    excluded_list_size: int
    non_auto_selectable_sense_count: int
    no_usable_sense_lemma_count: int
    no_usable_sense_lemma_ratio: float
    empty_definition_count: int
    ending_class_counts: Mapping[WordPos, Mapping[EndingClass, int]]
    parenthetical_removed_count: int
    sudachipy_version: str
    wordnet_sha256: str


def summarize_senses(senses: Iterable[Sense]) -> SenseStats:
    """語義の auto_selectable を集計する。

    Args:
        senses: すべての語義。

    Returns:
        集計の結果。語義が1つも無ければ、割合は0。
    """
    lemma_ids: set[int] = set()
    usable: set[int] = set()
    non_auto_selectable = 0
    for sense in senses:
        lemma_ids.add(sense.lemma_id)
        if sense.auto_selectable:
            usable.add(sense.lemma_id)
        else:
            non_auto_selectable += 1
    return SenseStats(
        non_auto_selectable_sense_count=non_auto_selectable,
        no_usable_sense_lemma_count=len(lemma_ids - usable),
        lemma_count=len(lemma_ids),
    )


def check_usable_ratio(stats: SenseStats) -> None:
    """自動で選べる語義が無い見出し語の割合が、上限を超えていないかを確かめる。

    Raises:
        BuildError: 上限(1%)を超えたとき。除外リストが語義を落としすぎている。
    """
    # 丸めた割合ではなく件数で比べる(丸めで上限ちょうどに見える場合を通さないため)
    if stats.no_usable_sense_lemma_count > MAX_NO_USABLE_SENSE_RATIO * stats.lemma_count:
        raise BuildError(
            f"自動で選べる語義が無い見出し語が {stats.no_usable_sense_lemma_count}件"
            f"({stats.no_usable_sense_lemma_ratio:.2%})あり、上限の"
            f"{MAX_NO_USABLE_SENSE_RATIO:.0%}を超えています。除外リストを見直してください"
        )


def write_build_report(report: BuildReport, path: Path) -> None:
    """報告をJSONで書く。キーを並べ替え、差分を読みやすくする。

    Args:
        report: ビルドの報告。
        path: 出力先のパス。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(_to_json(report), ensure_ascii=False, indent=2, sort_keys=True)
    # 途中で失敗しても前の報告を壊さないよう、一時ファイルに書いてから置き換える
    temporary = path.with_name(f".{path.name}.tmp")
    try:
        temporary.write_text(text + "\n", encoding="utf-8")
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _to_json(report: BuildReport) -> dict[str, object]:
    # json は dict 以外の Mapping を書けないため、Mapping の項目は dict に直す
    meta = report.meta
    return {
        **{field.name: getattr(report, field.name) for field in fields(report)},
        "meta": {
            **{field.name: getattr(meta, field.name) for field in fields(meta)},
            "lemma_count_by_pos": dict(meta.lemma_count_by_pos),
        },
        "ending_class_counts": {
            pos: dict(counts) for pos, counts in report.ending_class_counts.items()
        },
    }
