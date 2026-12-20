"""DictionaryBuilder の失敗の場合のテスト。

成功したときの中身は tests/integration/builder/test_build_sample.py(本物のSudachi)。ここでは
定義文の解析の結果に依存しないため、FakeTokenizer(定義文を1つの未知語にする)を使う。
"""

from pathlib import Path

import pytest

from deflitbuilder.dictionary_builder import DictionaryBuilder
from deflitbuilder.errors import BuildError
from fixtures.fake_tokenizer import FakeTokenizer
from fixtures.sample_wordnet import write_sample_inputs


@pytest.fixture
def builder() -> DictionaryBuilder:
    return DictionaryBuilder(FakeTokenizer({}), "core-test", "ライセンス")


@pytest.fixture
def inputs(tmp_path: Path) -> tuple[Path, Path]:
    return write_sample_inputs(tmp_path)


@pytest.fixture
def output(tmp_path: Path) -> Path:
    # 前のビルドの辞書がある
    path = tmp_path / "build" / "deflit-dict.sqlite"
    path.parent.mkdir()
    path.write_bytes(b"previous")
    return path


def test_builds_with_fake_tokenizer(
    builder: DictionaryBuilder, inputs: tuple[Path, Path], output: Path
) -> None:
    report = builder.build(*inputs, output)

    assert output.read_bytes() != b"previous"
    assert report.meta.lemma_count == 20
    # 末尾の語が無い(空の)定義文は、末尾の種類に数えない
    assert sum(sum(c.values()) for c in report.ending_class_counts.values()) == 22
    assert report.empty_definition_count == 1


def test_missing_excluded_list_fails_before_reading_wordnet(
    builder: DictionaryBuilder, tmp_path: Path, output: Path
) -> None:
    # 元データも無いが、除外リストの入れ忘れを先に知らせる
    with pytest.raises(BuildError, match="除外する語のリストがありません"):
        builder.build(tmp_path / "missing.db", tmp_path / "missing.txt", output)
    assert output.read_bytes() == b"previous"


def test_empty_excluded_list_fails(
    builder: DictionaryBuilder, inputs: tuple[Path, Path], output: Path
) -> None:
    wordnet, excluded = inputs
    excluded.write_text("# コメントだけ\n", encoding="utf-8")

    with pytest.raises(BuildError, match="語がありません"):
        builder.build(wordnet, excluded, output)
    assert output.read_bytes() == b"previous"


def test_missing_wordnet_fails(
    builder: DictionaryBuilder, inputs: tuple[Path, Path], tmp_path: Path, output: Path
) -> None:
    with pytest.raises(BuildError, match="日本語WordNetのファイルがありません"):
        builder.build(tmp_path / "missing.db", inputs[1], output)
    assert output.read_bytes() == b"previous"


def test_too_many_lemmas_without_usable_sense_fails_before_writing(
    builder: DictionaryBuilder, inputs: tuple[Path, Path], output: Path
) -> None:
    # Given: 多くの定義文に含まれる「の」を除外リストに入れる
    wordnet, excluded = inputs
    excluded.write_text("の\n", encoding="utf-8")

    # When / Then
    with pytest.raises(BuildError, match="上限の1%を超えています"):
        builder.build(wordnet, excluded, output)
    assert output.read_bytes() == b"previous"
