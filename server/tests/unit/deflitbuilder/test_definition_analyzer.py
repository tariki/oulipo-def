"""定義文の加工と解析(definition_analyzer)のテスト。

解析は FakeTokenizer で分け方だけを確かめる。本物のSudachiでの末尾の種類は
tests/sudachi/test_definition_analyzer.py。
"""

import pytest

from deflit.domain.text import Morpheme
from deflit.services.word_extractor import WordExtractor
from deflitbuilder.definition_analyzer import (
    CleanedDefinition,
    DefinitionAnalyzer,
    clean_definition,
)
from fixtures.fake_tokenizer import FakeTokenizer, morpheme
from fixtures.lemma_index import MapLemmaIndex


@pytest.mark.parametrize(
    ("raw", "text", "removed"),
    [
        ("ネコ科の動物", "ネコ科の動物", False),
        ("ネコ科の動物。", "ネコ科の動物", False),
        ("ネコ科の動物。 　", "ネコ科の動物", False),
        ("技術が欠如している、", "技術が欠如している", False),
        ("処罰の意図を発するために：", "処罰の意図を発するために", False),
        ("振り返る（一定期間、一連の出来事）", "振り返る", True),
        ("振り返る(一定期間)", "振り返る", True),
        ("振り返る（一定期間)", "振り返る", True),  # 全角と半角は区別しない
        ("木の棒（例えば（若い）モミの幹）", "木の棒", True),  # 入れ子
        ("木の棒（例えば）（若いモミの幹）", "木の棒（例えば）", True),  # 1回だけ
        ("消える。（略）", "消える", True),  # 除いた後の句点も除く
        ("（不明）", "", True),  # 括弧書きだけ
        ("顔文字）", "顔文字）", False),  # 対応する開き括弧が無い
        ("前（後", "前（後", False),
        ("", "", False),
    ],
)
def test_clean_definition(raw: str, text: str, removed: bool) -> None:
    assert clean_definition(raw) == CleanedDefinition(text, removed)


class _RaisingTokenizer:
    def tokenize(self, text: str) -> list[Morpheme]:
        raise AssertionError(text)


def _analyzer(sentences: dict[str, list[Morpheme]]) -> DefinitionAnalyzer:
    index = MapLemmaIndex.nouns(["猫", "本"])
    return DefinitionAnalyzer(WordExtractor(FakeTokenizer(sentences), index))


def test_last_token_becomes_ending_and_rest_body() -> None:
    analyzer = _analyzer({"猫の本": [morpheme("猫"), morpheme("の", "particle"), morpheme("本")]})

    analyzed = analyzer.analyze("猫の本。")

    assert analyzed.definition == "猫の本"
    assert [t.surface for t in analyzed.body] == ["猫", "の"]
    assert analyzed.ending is not None
    assert analyzed.ending.token.surface == "本"
    assert analyzed.ending.ending_class == "nominal"
    assert not analyzed.parenthetical_removed


def test_trailing_symbol_becomes_other_ending() -> None:
    # 記号を飛ばすと、記号が ending の後ろに残り、つなげても解析結果に戻らないため
    analyzer = _analyzer({"猫＊": [morpheme("猫"), morpheme("＊", "symbol")]})

    analyzed = analyzer.analyze("猫＊")

    assert [t.surface for t in analyzed.body] == ["猫"]
    assert analyzed.ending is not None
    assert (analyzed.ending.token.surface, analyzed.ending.ending_class) == ("＊", "other")


def test_body_and_ending_rebuild_the_analysis() -> None:
    morphemes = [morpheme("本"), morpheme("の", "particle"), morpheme("猫")]
    extractor = WordExtractor(FakeTokenizer({"本の猫": morphemes}), MapLemmaIndex.nouns(["猫"]))
    analyzed = DefinitionAnalyzer(extractor).analyze("本の猫（略）")

    assert analyzed.ending is not None
    assert (*analyzed.body, analyzed.ending.token) == extractor.extract("本の猫")
    assert analyzed.parenthetical_removed


def test_empty_definition_has_no_ending_and_is_not_analyzed() -> None:
    index = MapLemmaIndex.nouns([])
    analyzer = DefinitionAnalyzer(WordExtractor(_RaisingTokenizer(), index))

    analyzed = analyzer.analyze("（括弧書きだけ）")

    assert (analyzed.definition, analyzed.body, analyzed.ending) == ("", (), None)
    assert analyzed.parenthetical_removed
