import dataclasses
from typing import get_args

import pytest

from deflit.domain.text import Morpheme
from deflit.domain.token import ConjClass, Form, MorphInfo, Token, WordInfo, WordPos


def test_word_pos_values_match_functional_design() -> None:
    assert get_args(WordPos) == ("n", "v", "a")


def test_form_values_match_functional_design() -> None:
    # 機能設計書「4. 活用の合わせ」ステップ1の表の順
    assert get_args(Form) == (
        "terminal",
        "attributive",
        "continuative",
        "te_ta",
        "negative",
        "passive_causative",
        "conditional",
        "volitional",
        "adverbial",
        "adj_te",
        "adj_negative",
        "unsupported",
    )


def test_conj_class_values_match_functional_design() -> None:
    assert get_args(ConjClass) == (
        "godan",
        "ichidan",
        "sahen",
        "kahen",
        "adjective",
        "adjectival_noun",
    )


def test_morph_info_of_takes_pos1_dictionary_form_and_conj_type() -> None:
    # Given: 濁った「だ」(「読んだ」の「だ」。辞書形は「だ」、正規化表記は「た」)
    morpheme = Morpheme(
        "だ", "だ", "た", ("助動詞", "*", "*", "*", "助動詞-タ", "終止形-一般"), False
    )

    # When
    info = MorphInfo.of(morpheme)

    # Then
    assert info == MorphInfo(pos1="助動詞", dictionary_form="だ", conj_type="助動詞-タ")


def test_token_is_word_only_when_word_info_exists() -> None:
    morph = MorphInfo("名詞", "猫", "*")
    assert Token("猫", WordInfo(pos="n", lemma_id=1), morph).is_word
    assert not Token("は", None, MorphInfo("助詞", "は", "*")).is_word


def test_word_info_holds_copula_token_for_adjectival_noun() -> None:
    # Given: 「立派な」の「な」
    copula = Token("な", None, MorphInfo("助動詞", "だ", "助動詞-ダ"))

    # When
    word = WordInfo(
        pos="a", lemma_id=7, form="attributive", conj="adjectival_noun", base="立派", copula=copula
    )

    # Then
    assert word.copula is not None
    assert word.copula.surface == "な"


def test_token_is_frozen() -> None:
    token = Token("猫", None, MorphInfo("名詞", "猫", "*"))
    with pytest.raises(dataclasses.FrozenInstanceError):
        token.surface = "犬"  # type: ignore[misc]
