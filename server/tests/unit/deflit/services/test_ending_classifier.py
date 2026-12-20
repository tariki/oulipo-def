"""定義文の末尾の種類(ending_classifier)のテスト。Token は手で作る。

本物のSudachiでの確認は tests/sudachi/test_definition_analyzer.py。
"""

import pytest

from deflit.domain.dictionary import Ending, EndingClass
from deflit.domain.token import MorphInfo, Token, WordInfo
from deflit.services.ending_classifier import classify_ending


def _verb(surface: str, base: str, conj_type: str, conj: str = "godan") -> Token:
    return Token(
        surface,
        WordInfo("v", 1, form="terminal", conj=conj, base=base),  # type: ignore[arg-type]
        MorphInfo("動詞", base, conj_type),
    )


def _text(surface: str, pos1: str, dictionary_form: str, conj_type: str = "*") -> Token:
    return Token(surface, None, MorphInfo(pos1, dictionary_form, conj_type))


@pytest.mark.parametrize(
    ("token", "ending_class", "godan_row"),
    [
        (_verb("書く", "書く", "五段-カ行"), "godan", "カ"),
        (_verb("言う", "言う", "五段-ワア行"), "godan", "ワア"),
        (_verb("消える", "消える", "下一段-ア行", "ichidan"), "ichidan", None),
        (_verb("減少する", "減少する", "サ行変格", "sahen"), "sahen", None),
        (_verb("来る", "来る", "カ行変格", "kahen"), "kahen", None),
        (_text("せる", "助動詞", "せる", "下一段-サ行"), "ichidan", None),
        (_text("れる", "助動詞", "れる", "助動詞-レル"), "ichidan", None),
        (_text("ない", "助動詞", "ない", "助動詞-ナイ"), "adjective", None),
        (_text("た", "助動詞", "た", "助動詞-タ"), "past", None),
        (_text("だ", "助動詞", "だ", "助動詞-ダ"), "copula", None),
        (_text("ます", "助動詞", "ます", "助動詞-マス"), "other", None),
        (_text("さま", "名詞", "さま"), "nominal", None),
        (_text("ために", "助詞", "に"), "other", None),
        (_text("＊", "補助記号", "＊"), "other", None),
    ],
)
def test_ending_class_and_godan_row(
    token: Token, ending_class: EndingClass, godan_row: str | None
) -> None:
    ending = classify_ending(token)
    assert (ending.ending_class, ending.godan_row) == (ending_class, godan_row)


def test_verb_ending_uses_dictionary_form_without_form() -> None:
    # Given: 連体形と同じ表記の動詞(Sudachiが連体形とすることがある)
    token = Token(
        "経る",
        WordInfo("v", 7, form="attributive", conj="ichidan", base="経る"),
        MorphInfo("動詞", "経る", "下一段-ハ行"),
    )

    # Then: 活用形は持たない(置き換えるときに決める)
    assert classify_ending(token) == Ending(
        Token("経る", WordInfo("v", 7, conj="ichidan", base="経る"), token.morph), "ichidan"
    )


def test_sahen_verb_in_continuative_form_becomes_dictionary_form() -> None:
    token = Token(
        "減少し",
        WordInfo("v", 5, form="continuative", conj="sahen", base="減少する"),
        MorphInfo("動詞", "する", "サ行変格"),
    )
    ending = classify_ending(token)
    assert ending.token.surface == "減少する"
    assert ending.token.word is not None
    assert ending.token.word.form is None


def test_conjugated_text_becomes_dictionary_form() -> None:
    # 「…で」(判定詞の連用形)は「だ」として持つ
    ending = classify_ending(_text("で", "助動詞", "だ", "助動詞-ダ"))
    assert ending == Ending(_text("だ", "助動詞", "だ", "助動詞-ダ"), "copula")


def test_unconjugated_text_is_kept() -> None:
    token = _text("に", "助詞", "に")
    assert classify_ending(token) == Ending(token, "other")


def test_adjectival_noun_with_copula_is_copula_ending() -> None:
    # Given: 「…が立派な」で終わる(形状詞の語の後ろに「な」)
    copula = Token("な", None, MorphInfo("助動詞", "だ", "助動詞-ダ"))
    token = Token(
        "立派",
        WordInfo("a", 3, form="attributive", conj="adjectival_noun", base="立派", copula=copula),
        MorphInfo("形状詞", "立派", "*"),
    )

    # When
    ending = classify_ending(token)

    # Then: 「だ」の系列で種類を決め、「な」は辞書形の「だ」にする
    assert ending.ending_class == "copula"
    assert ending.token.surface == "立派"
    assert ending.token.word == WordInfo(
        "a",
        3,
        conj="adjectival_noun",
        base="立派",
        copula=Token("だ", None, MorphInfo("助動詞", "だ", "助動詞-ダ")),
    )


def test_noun_word_keeps_surface() -> None:
    token = Token("図書館", WordInfo("n", 2), MorphInfo("名詞", "図書館", "*"))
    assert classify_ending(token) == Ending(token, "nominal")
