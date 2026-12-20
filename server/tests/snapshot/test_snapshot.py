# 流用元: oulipo-s-7@b2c3771 server/tests/snapshot/test_snapshot.py
"""スナップショットテスト(マーカー snapshot。本物の変換用辞書が必要)。

標準の文章3本(data/standard-texts/)を深さ3で変換し、期待値(expected/)と比べる。辞書や変換の
処理を変えて結果が変わったら、`pytest -m snapshot --update-snapshots` で期待値を作り直し、差分が
意図どおりかをプルリクエストに書く(開発ガイドライン「スナップショットの更新」)。

期待値は要点だけにする(段ごとの文字数、深さ1・2の文章の各行、深さ0の語ごとの
[表記, 見出し語, 状態])。
S+7との違い: APIの応答ではなく、変換処理(TransformService)の結果で比べる(Web APIはまだ無いため)。
"""

import difflib
import json
from pathlib import Path
from typing import Final

import pytest

from deflit.services.response_builder import WordSegment
from deflit.services.transform_service import TransformService, TransformView
from deflitbuilder.__main__ import REPO_ROOT
from deflitbuilder.quality_report import QUALITY_DEPTH, list_standard_texts

pytestmark = pytest.mark.snapshot

EXPECTED_DIR: Final = Path(__file__).with_name("expected")
TEXTS: Final = list_standard_texts(REPO_ROOT / "data" / "standard-texts")
QUALITY_REPORT: Final = REPO_ROOT / "data" / "reports" / "quality-report.json"
# 期待値に文章を書く深さ(深い段は長くなりすぎるため、文字数だけを書く)
_TEXT_DEPTHS: Final = (1, 2)
# 差分を表示する上限の行数(全部出すと読めないため)
_DIFF_LINES: Final = 40


def _dump(version: str, view: TransformView) -> str:
    """期待値の形に書く。文章の行と語は1行に1つにし、差分を読みやすくする。"""
    header: dict[str, object] = {
        "dictionaryVersion": version,
        "depth": QUALITY_DEPTH,
        "stageChars": [stage.char_count for stage in view.stages],
    }
    lines = ["{"]
    lines += [f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}," for k, v in header.items()]
    for depth in _TEXT_DEPTHS:
        text_lines = view.stages[depth].text.split("\n") if depth < len(view.stages) else []
        lines.append(f'  "depth{depth}": [')
        lines += _items([json.dumps(line, ensure_ascii=False) for line in text_lines])
        lines.append("  ],")
    words = [
        json.dumps([s.text, s.lemma, s.status], ensure_ascii=False)
        for s in view.stages[0].segments
        if isinstance(s, WordSegment)
    ]
    lines.append('  "words": [')
    lines += _items(words)
    lines += ["  ]", "}"]
    return "\n".join(lines) + "\n"


def _items(items: list[str]) -> list[str]:
    return [f"    {item}," for item in items[:-1]] + [f"    {item}" for item in items[-1:]]


@pytest.mark.parametrize(("name", "text"), TEXTS, ids=[name for name, _ in TEXTS])
def test_snapshot_matches_expected(
    real_service: TransformService, request: pytest.FixtureRequest, name: str, text: str
) -> None:
    # Given
    expected_path = EXPECTED_DIR / f"{name}.json"

    # When
    view = real_service.view(real_service.transform(text, QUALITY_DEPTH))

    # Then
    actual = _dump(real_service.dictionary_version, view)
    if request.config.getoption("--update-snapshots"):
        expected_path.write_text(actual, encoding="utf-8")
        return
    assert expected_path.is_file(), (
        f"期待値がありません: {expected_path}(--update-snapshots で作ってください)"
    )
    expected = expected_path.read_text(encoding="utf-8")
    if actual != expected:
        diff = difflib.unified_diff(
            expected.splitlines(), actual.splitlines(), "期待値", "今回の結果", lineterm=""
        )
        shown = "\n".join(list(diff)[:_DIFF_LINES])
        pytest.fail(
            f"{name} の変換結果が期待値と違います。意図した変化なら"
            f" --update-snapshots で作り直してください。\n{shown}"
        )


@pytest.mark.parametrize(("name", "text"), TEXTS, ids=[name for name, _ in TEXTS])
def test_quality_report_matches_transform(
    real_service: TransformService, name: str, text: str
) -> None:
    """コミット済みの品質の報告の数が、変換の結果(firstStage)と一致する。"""
    report = json.loads(QUALITY_REPORT.read_text(encoding="utf-8"))
    entry = next(t for t in report["texts"] if t["name"] == name)["first_stage"]

    counts = real_service.view(real_service.transform(text, QUALITY_DEPTH)).first_stage

    assert report["depth"] == QUALITY_DEPTH
    assert (entry["word_count"], entry["replaced_count"], entry["inflectable_count"]) == (
        counts.word_count,
        counts.replaced_count,
        counts.inflectable_count,
    )


def test_standard_texts_exist_and_fit_input_limit() -> None:
    """標準の文章が3本あり、入力の上限(2,000文字)に収まり、文の切れ目で終わること。"""
    assert [name for name, _ in TEXTS] == ["chumon", "rashomon", "wagahai"]
    for name, text in TEXTS:
        assert 0 < len(text) <= 2_000, name
        assert text.endswith("。"), name
