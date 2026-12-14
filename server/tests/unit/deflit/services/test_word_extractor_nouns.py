# 流用元: oulipo-s-7@b2c3771 server/tests/unit/s7/services/test_noun_extractor.py
"""語の抽出の名詞(機能設計書「1. 語の抽出」ステップ2)。品詞を固定するため FakeTokenizer を使う。"""

from collections.abc import Sequence

import pytest

from deflit.domain.text import Morpheme
from deflit.services.word_extractor import WordExtractor
from fixtures.fake_tokenizer import FakeTokenizer, MorphemeKind, morpheme
from fixtures.lemma_index import MapLemmaIndex

Shape = str | tuple[str, str | None]


def _extract(morphemes: Sequence[Morpheme], lexicon: Sequence[str]) -> list[Shape]:
    """抽出して、テキストは表記、名詞は(表記, 引き当てた見出し語)にする。テキストはつなげる。"""
    text = "".join(m.surface for m in morphemes)
    index = MapLemmaIndex.nouns(lexicon)
    tokens = WordExtractor(FakeTokenizer({text: morphemes}), index).extract(text)
    # どの場合も、つなげると元の文章に戻る
    assert "".join(t.surface for t in tokens) == text
    shapes: list[Shape] = []
    for token in tokens:
        if token.word is not None:
            assert token.word.pos == "n"
            shapes.append((token.surface, index.surface_of(token.word.lemma_id)))
        elif shapes and isinstance(shapes[-1], str):
            shapes[-1] += token.surface
        else:
            shapes.append(token.surface)
    return shapes


def _m(*items: tuple[str, MorphemeKind]) -> list[Morpheme]:
    return [morpheme(surface, kind) for surface, kind in items]


@pytest.mark.parametrize(
    ("morphemes", "lexicon", "expected"),
    [
        # 機能設計書「最長一致によるまとめ」の例
        (
            _m(("図書", "noun"), ("館", "suffix"), ("司書", "noun")),
            ["図書館", "図書", "司書"],
            [("図書館", "図書館"), ("司書", "司書")],
        ),
        (_m(("科学", "noun"), ("者", "suffix")), ["科学者", "科学"], [("科学者", "科学者")]),
        (_m(("ネコ", "noun"), ("科", "suffix")), ["ネコ科", "ネコ"], [("ネコ科", "ネコ科")]),
        (_m(("三", "numeral"), ("角形", "suffix")), ["三角形"], [("三角形", "三角形")]),
        # 「子供たち」が辞書に無ければ「子供」だけ。「たち」はテキストとして残る
        (_m(("子供", "noun"), ("たち", "suffix")), ["子供"], [("子供", "子供"), "たち"]),
        # 固有名詞を含む複合語は、辞書にあれば1語
        (_m(("東京", "proper"), ("湾", "noun")), ["東京湾"], [("東京湾", "東京湾")]),
    ],
)
def test_extract_merges_compounds_in_dictionary(
    morphemes: list[Morpheme], lexicon: list[str], expected: list[Shape]
) -> None:
    assert _extract(morphemes, lexicon) == expected


def test_extract_keeps_single_common_noun_not_in_dictionary() -> None:
    """1形態素の普通名詞は、辞書に無くても名詞にする(not_in_dictionary として表示するため)。"""
    assert _extract(_m(("未知語", "noun")), []) == [("未知語", None)]


@pytest.mark.parametrize(
    ("surface", "kind"),
    [
        ("東京", "proper"),  # 単独の固有名詞
        ("三", "numeral"),  # 単独の数詞
        ("館", "suffix"),  # 単独の接尾辞
        ("御", "prefix"),  # 単独の接頭辞
        ("私", "pronoun"),  # 代名詞
    ],
)
def test_extract_skips_non_target_single_morpheme(surface: str, kind: MorphemeKind) -> None:
    # Given: 辞書にあっても対象外
    assert _extract(_m((surface, kind)), [surface]) == [surface]


def test_extract_skips_formal_noun_by_surface() -> None:
    """形式名詞は表記で判定する。「こと」は対象外、「事」は対象。"""
    shapes = _extract(
        _m(("こと", "noun"), ("と", "particle"), ("事", "noun")),
        ["こと", "事"],
    )
    assert shapes == ["ことと", ("事", "事")]


def test_extract_pronoun_breaks_candidate_run() -> None:
    """代名詞は候補区間に入らないため、前後の語をつなげない。"""
    shapes = _extract(_m(("猫", "noun"), ("私", "pronoun"), ("達", "suffix")), ["猫私達", "猫"])
    assert shapes == [("猫", "猫"), "私達"]


@pytest.mark.parametrize(
    ("item", "lexicon", "lemma"),
    [
        (morpheme("ＤＮＡ"), ["DNA"], "DNA"),  # NFKC
        (morpheme("子ども", normalized_form="子供"), ["子供"], "子供"),  # 正規化表記
        (morpheme("猫", normalized_form="ネコ"), ["猫", "ネコ"], "猫"),  # 表記が先
    ],
)
def test_lookup_order(item: Morpheme, lexicon: list[str], lemma: str) -> None:
    assert _extract([item], lexicon) == [(item.surface, lemma)]


def test_lookup_uses_normalized_form_only_for_single_morpheme() -> None:
    # Given: 「子ども達」の正規化表記をつなげた「子供達」は辞書にあるが、2形態素なので使わない
    morphemes = [morpheme("子ども", normalized_form="子供"), morpheme("達", "suffix")]

    # When
    shapes = _extract(morphemes, ["子供達", "子供"])

    # Then: 1形態素の「子ども」だけが正規化表記で見つかる
    assert shapes == [("子ども", "子供"), "達"]


def test_extract_window_is_eight_morphemes() -> None:
    # Given: 9形態素の連結と8形態素の連結が辞書にある
    morphemes = [morpheme(c) for c in "ABCDEFGHI"]

    # When
    shapes = _extract(morphemes, ["ABCDEFGHI", "ABCDEFGH"])

    # Then: 9形態素は試さず、8形態素でまとめる
    assert shapes == [("ABCDEFGH", "ABCDEFGH"), ("I", None)]


def test_extract_finds_compound_across_window_boundary() -> None:
    """区間を8個ずつに切らないため、10形態素の区間の9・10個目にまたがる辞書語も見つかる。"""
    shapes = _extract([morpheme(c) for c in "ABCDEFGHIJ"], ["HIJ"])

    assert shapes[-1] == ("HIJ", "HIJ")
    assert len(shapes) == 8


def test_extract_keeps_each_text_morpheme_as_token() -> None:
    """テキストの Token は形態素1つ(後ろの語を見るため、まとめない)。"""
    morphemes = _m(("猫", "noun"), ("が", "particle"), ("、", "symbol"), (" ", "space"))
    text = "".join(m.surface for m in morphemes)

    tokens = WordExtractor(FakeTokenizer({text: morphemes}), MapLemmaIndex.nouns(["猫"])).extract(
        text
    )

    assert [t.surface for t in tokens] == ["猫", "が", "、", " "]
    assert [t.is_word for t in tokens] == [True, False, False, False]
    assert tokens[1].morph.pos1 == "助詞"


def test_extract_compound_needs_common_noun_or_suffix() -> None:
    """固有名詞と数詞だけの連結は、辞書にあっても1語にしない。"""
    assert _extract(_m(("東京", "proper"), ("3", "numeral")), ["東京3"]) == ["東京3"]


def test_extract_empty_text() -> None:
    tokens = WordExtractor(FakeTokenizer({"": []}), MapLemmaIndex.nouns([])).extract("")
    assert tokens == ()
