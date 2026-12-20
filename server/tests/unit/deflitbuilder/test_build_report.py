"""ビルドの報告(build_report)のテスト。"""

import json
from pathlib import Path
from types import MappingProxyType

import pytest

from deflit.domain.dictionary import DictionaryMeta, Sense
from deflitbuilder.build_report import (
    MAX_NO_USABLE_SENSE_RATIO,
    BuildReport,
    SenseStats,
    check_usable_ratio,
    summarize_senses,
    write_build_report,
)
from deflitbuilder.errors import BuildError


def _sense(lemma_id: int, synset_id: str, *, auto: bool) -> Sense:
    return Sense(lemma_id, synset_id, 0, 0, auto)


def test_summarize_senses_counts_lemmas_without_usable_sense() -> None:
    # Given: 見出し語0は使える語義が1つある。1は全部使えない。2は全部使える
    senses = [
        _sense(0, "1-n", auto=False),
        _sense(0, "2-n", auto=True),
        _sense(1, "3-n", auto=False),
        _sense(1, "4-n", auto=False),
        _sense(2, "5-n", auto=True),
    ]

    # When
    stats = summarize_senses(senses)

    # Then
    assert stats == SenseStats(
        non_auto_selectable_sense_count=3, no_usable_sense_lemma_count=1, lemma_count=3
    )
    assert stats.no_usable_sense_lemma_ratio == 0.333333  # 小数6桁で丸める


def test_summarize_no_senses() -> None:
    stats = summarize_senses([])
    assert stats == SenseStats(0, 0, 0)
    assert stats.no_usable_sense_lemma_ratio == 0.0


@pytest.mark.parametrize(("count", "lemmas"), [(0, 100), (1, 100), (0, 0)])
def test_check_usable_ratio_passes_up_to_limit(count: int, lemmas: int) -> None:
    assert MAX_NO_USABLE_SENSE_RATIO == 0.01
    check_usable_ratio(SenseStats(0, count, lemmas))


def test_check_usable_ratio_fails_above_limit() -> None:
    with pytest.raises(BuildError, match=r"12件\(1\.20%\)あり、上限の1%を超えています"):
        check_usable_ratio(SenseStats(30, 12, 1000))


def test_check_usable_ratio_compares_counts_not_rounded_ratio() -> None:
    # Given: 1,000万語のうち100,001語(1.00001%)。丸めた割合は 0.01 で上限ちょうどに見える
    stats = SenseStats(0, 100_001, 10_000_000)
    assert stats.no_usable_sense_lemma_ratio == MAX_NO_USABLE_SENSE_RATIO

    with pytest.raises(BuildError):
        check_usable_ratio(stats)


def test_write_build_report_sorts_keys_and_accepts_mappings(tmp_path: Path) -> None:
    # Given: Mapping の項目に dict 以外(読み取り専用の Mapping)を渡す
    meta = DictionaryMeta(
        dictionary_version="2026.12.0",
        wordnet_version="wnjpn-1.1",
        sudachidict_version="core-20261015",
        built_at="2026-12-14",
        format_version=1,
        lemma_count=3,
        lemma_count_by_pos=MappingProxyType({"v": 1, "a": 1, "n": 1}),
        synset_count=3,
    )
    report = BuildReport(
        meta=meta,
        excluded_list_size=25,
        non_auto_selectable_sense_count=4,
        no_usable_sense_lemma_count=1,
        no_usable_sense_lemma_ratio=0.333333,
        empty_definition_count=0,
        ending_class_counts=MappingProxyType({"v": MappingProxyType({"ichidan": 2, "godan": 1})}),
        parenthetical_removed_count=1,
        sudachipy_version="0.7.0",
        wordnet_sha256="ab" * 32,
    )
    path = tmp_path / "reports" / "build-report.json"

    # When
    write_build_report(report, path)

    # Then
    text = path.read_text(encoding="utf-8")
    assert text.endswith("}\n")
    value = json.loads(text)
    assert value["meta"]["lemma_count_by_pos"] == {"a": 1, "n": 1, "v": 1}
    assert value["ending_class_counts"] == {"v": {"godan": 1, "ichidan": 2}}
    assert value["no_usable_sense_lemma_ratio"] == 0.333333
    assert list(value) == sorted(value)
    assert text.index('"godan"') < text.index('"ichidan"')
    assert [p.name for p in path.parent.iterdir()] == ["build-report.json"]


def test_write_build_report_removes_temporary_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Given: 前の報告があり、置き換えが失敗する
    path = tmp_path / "build-report.json"
    path.write_text("previous", encoding="utf-8")

    def fail(self: Path, target: Path) -> Path:
        raise OSError("disk full")

    monkeypatch.setattr(Path, "replace", fail)
    report = BuildReport(
        meta=DictionaryMeta("v", "w", "s", "2026-12-14", 1, 0, {"a": 0, "n": 0, "v": 0}, 0),
        excluded_list_size=1,
        non_auto_selectable_sense_count=0,
        no_usable_sense_lemma_count=0,
        no_usable_sense_lemma_ratio=0.0,
        empty_definition_count=0,
        ending_class_counts={},
        parenthetical_removed_count=0,
        sudachipy_version="0.7.0",
        wordnet_sha256="ab" * 32,
    )

    # When / Then
    with pytest.raises(OSError, match="disk full"):
        write_build_report(report, path)
    assert path.read_text(encoding="utf-8") == "previous"
    assert [p.name for p in tmp_path.iterdir()] == ["build-report.json"]
