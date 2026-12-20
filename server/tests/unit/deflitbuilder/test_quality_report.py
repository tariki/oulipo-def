# 流用元: oulipo-s-7@b2c3771 server/tests/unit/s7builder/test_quality_report.py
"""品質の報告(quality_report)のテスト。小さな辞書(small_dictionary)を使う。"""

import json
from pathlib import Path

import pytest

from deflit.composition import build_transform_service
from deflitbuilder.quality_report import (
    QUALITY_DEPTH,
    PosQuality,
    QualityReport,
    QualityReporter,
    StageQuality,
    TextQuality,
    baseline_from,
    count_compared,
    find_drops,
    list_standard_texts,
    read_standard_text,
    write_quality_report,
)
from fixtures.sample_wordnet import SmallDictionary

TEXTS = {
    "a": "# 出典\n# 2行目\n\n猫が走った。",
    "b": "立派な鳥が走者たちと消えた。",
}


@pytest.fixture(scope="module")
def texts_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("texts")
    for name, text in TEXTS.items():
        (directory / f"{name}.txt").write_text(text, encoding="utf-8")
    (directory / "ignored.md").write_text("対象外", encoding="utf-8")
    return directory


@pytest.fixture(scope="module")
def report(small_dictionary: SmallDictionary, texts_dir: Path) -> QualityReport:
    return QualityReporter().report(small_dictionary.path, texts_dir)


def test_read_standard_text_skips_header_and_blank_lines(tmp_path: Path) -> None:
    path = tmp_path / "t.txt"
    path.write_text("# 出典\n# 2行目\n\n\n本文1\n\n本文2\n", encoding="utf-8")
    assert read_standard_text(path) == "本文1\n\n本文2"


def test_list_standard_texts_in_name_order(texts_dir: Path) -> None:
    assert list_standard_texts(texts_dir) == [
        ("a", "猫が走った。"),
        ("b", TEXTS["b"]),
    ]  # .md は除く


def test_report_counts_first_stage(report: QualityReport) -> None:
    assert report.depth == QUALITY_DEPTH
    assert [t.name for t in report.texts] == ["a", "b"]
    first = report.texts[0]
    assert first.chars == len("猫が走った。")
    # 猫(名詞)と走っ(動詞)をどちらも置き換えた
    assert first.first_stage == StageQuality(2, 0, 2, 0, 1, 100.0, 0.0)
    assert first.by_pos["n"] == PosQuality(1, 1, 0, 100.0)
    assert first.by_pos["v"] == PosQuality(1, 1, 0, 100.0)
    assert first.by_pos["a"] == PosQuality(0, 0, 0, 0.0)
    assert first.stage_chars[:2] == (6, len("ネコ科の動物が速く進んだ。"))
    assert len(first.stage_chars) == QUALITY_DEPTH + 1
    assert first.truncated_depth is None
    assert len(first.later_stages) == QUALITY_DEPTH - 1


def test_report_matches_transform_service(
    report: QualityReport, small_dictionary: SmallDictionary
) -> None:
    """数え方が、レスポンスの firstStage(response_builder)と同じであること。"""
    service = build_transform_service(small_dictionary.path)
    for name, text in TEXTS.items():
        body = text.split("\n\n")[-1]
        counts = service.view(service.transform(body, QUALITY_DEPTH)).first_stage
        stage = next(t for t in report.texts if t.name == name).first_stage
        assert (
            stage.word_count,
            stage.excluded_count,
            stage.replaced_count,
            stage.cannot_inflect_count,
            stage.inflectable_count,
        ) == (
            counts.word_count,
            counts.excluded_count,
            counts.replaced_count,
            counts.cannot_inflect_count,
            counts.inflectable_count,
        )


def test_rates_have_two_decimals(report: QualityReport) -> None:
    # 「立派な鳥が走者たちと消えた。」: 鳥は辞書に無い
    stage = report.texts[1].first_stage
    assert stage.replaced_rate == round(stage.replaced_count / stage.word_count * 100, 2)


def _report_with(replaced: float, cannot: float) -> QualityReport:
    stage = StageQuality(10, 0, 0, 0, 0, replaced, cannot)
    text = TextQuality("a", 1, (1,), None, stage, (), {})
    return QualityReport("v", QUALITY_DEPTH, (text,))


@pytest.mark.parametrize(
    ("replaced", "cannot", "expected"),
    [
        (75.0, 10.0, []),  # 変わらない
        (70.01, 14.99, []),  # 5ポイント未満
        (70.0, 10.0, ["a: 置換率 70.00% が基準値 75.00% から 5.00 ポイント下がりました"]),
        (75.0, 15.0, ["a: 合わせ損ない率 15.00% が基準値 10.00% から 5.00 ポイント上がりました"]),
        (90.0, 0.0, []),  # 良くなった
    ],
)
def test_find_drops(replaced: float, cannot: float, expected: list[str]) -> None:
    baseline = {"texts": {"a": {"replaced_rate": 75.0, "cannot_inflect_rate": 10.0}}}
    assert find_drops(_report_with(replaced, cannot), baseline) == expected


@pytest.mark.parametrize(
    ("base", "now", "expected_count"),
    [
        ((11.79, 0.0), (6.79, 0.0), 1),  # 差をそのまま引くと 4.999999999999999 になる組
        ((0.0, 28.62), (0.0, 33.62), 1),
        ((11.79, 0.0), (6.80, 0.0), 0),  # 4.99ポイント
        ((11.79, 0.0), (6.78, 0.0), 1),  # 5.01ポイント
    ],
)
def test_find_drops_exactly_five_points_despite_float_error(
    base: tuple[float, float], now: tuple[float, float], expected_count: int
) -> None:
    baseline = {"texts": {"a": {"replaced_rate": base[0], "cannot_inflect_rate": base[1]}}}
    assert len(find_drops(_report_with(*now), baseline)) == expected_count


@pytest.mark.parametrize(
    "baseline",
    [
        {},
        {"texts": []},
        {"texts": {"other": {"replaced_rate": 99.0}}},  # 基準値に無い文章
        {"texts": {"a": "x"}},
        {"texts": {"a": {"replaced_rate": "99", "cannot_inflect_rate": True}}},  # 形の違う値
    ],
)
def test_find_drops_ignores_missing_or_malformed_baseline(baseline: dict[str, object]) -> None:
    assert find_drops(_report_with(0.0, 100.0), baseline) == []
    # 黙って比べなくなったことを、コマンドが警告できるように数える
    assert count_compared(_report_with(0.0, 100.0), baseline) == 0


def test_baseline_from_report_round_trips(report: QualityReport) -> None:
    baseline = baseline_from(report)

    assert find_drops(report, baseline) == []
    assert count_compared(report, baseline) == len(report.texts)
    assert baseline["texts"] == {
        t.name: {
            "replaced_rate": t.first_stage.replaced_rate,
            "cannot_inflect_rate": t.first_stage.cannot_inflect_rate,
        }
        for t in report.texts
    }


@pytest.mark.parametrize("text", ["", "あ" * 2_001])
def test_report_rejects_texts_outside_input_limit(
    small_dictionary: SmallDictionary, tmp_path: Path, text: str
) -> None:
    (tmp_path / "long.txt").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="1〜2000文字ではありません"):
        QualityReporter().report(small_dictionary.path, tmp_path)


def test_write_quality_report_sorts_keys(report: QualityReport, tmp_path: Path) -> None:
    path = tmp_path / "reports" / "quality-report.json"

    write_quality_report(report, path)

    text = path.read_text(encoding="utf-8")
    value = json.loads(text)
    assert text.endswith("}\n")
    assert list(value) == sorted(value)
    assert value["texts"][0]["by_pos"]["v"]["replaced_rate"] == 100.0
    assert [p.name for p in path.parent.iterdir()] == ["quality-report.json"]


def test_write_quality_report_removes_temporary_on_failure(
    report: QualityReport, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "out"
    out.mkdir()
    path = out / "quality-report.json"
    path.write_text("previous", encoding="utf-8")

    def fail(self: Path, target: Path) -> Path:
        raise OSError("disk full")

    monkeypatch.setattr(Path, "replace", fail)

    with pytest.raises(OSError, match="disk full"):
        write_quality_report(report, path)
    assert path.read_text(encoding="utf-8") == "previous"
    assert [p.name for p in out.iterdir()] == ["quality-report.json"]
