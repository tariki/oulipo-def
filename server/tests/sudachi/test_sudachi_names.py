"""機能設計書「Sudachiの名前との対応」の表のすべての行を、本物のSudachiの出力で確かめる。

SudachiPy・SudachiDict-core を上げるときは必ず通す(PRDのリスク10)。
"""

import pytest

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.domain.dictionary import EndingClass
from deflit.domain.text import Morpheme
from deflit.services.sudachi_names import FormGroup, ending_class_of, form_group_of, godan_row_of

pytestmark = pytest.mark.sudachi


@pytest.fixture(scope="module")
def tokenizer() -> SudachiTokenizer:
    return SudachiTokenizer()


def _find(tokenizer: SudachiTokenizer, text: str, surface: str) -> Morpheme:
    return next(m for m in tokenizer.tokenize(text) if m.surface == surface)


@pytest.mark.parametrize(
    ("text", "surface", "expected"),
    [
        # 活用型の表(五段の各行)
        ("書く", "書く", ("五段-カ行", "godan", "カ")),
        ("泳ぐ", "泳ぐ", ("五段-ガ行", "godan", "ガ")),
        ("話す", "話す", ("五段-サ行", "godan", "サ")),
        ("待つ", "待つ", ("五段-タ行", "godan", "タ")),
        ("死ぬ", "死ぬ", ("五段-ナ行", "godan", "ナ")),
        ("呼ぶ", "呼ぶ", ("五段-バ行", "godan", "バ")),
        ("読む", "読む", ("五段-マ行", "godan", "マ")),
        ("取る", "取る", ("五段-ラ行", "godan", "ラ")),
        ("買う", "買う", ("五段-ワア行", "godan", "ワア")),
        # 一段・サ変・カ変・形容詞
        ("起きる", "起きる", ("上一段-カ行", "ichidan", None)),
        ("食べる", "食べる", ("下一段-バ行", "ichidan", None)),
        ("勉強する", "する", ("サ行変格", "sahen", None)),
        ("来る", "来る", ("カ行変格", "kahen", None)),
        ("美しい", "美しい", ("形容詞", "adjective", None)),
        # 助動詞(EndingClass のみの行)
        ("食べさせる", "させる", ("下一段-サ行", "ichidan", None)),
        ("読まれる", "れる", ("助動詞-レル", "ichidan", None)),
        ("読まない", "ない", ("助動詞-ナイ", "adjective", None)),
        ("読みたい", "たい", ("助動詞-タイ", "adjective", None)),
        ("読んだ", "だ", ("助動詞-タ", "past", None)),
        ("静かだ", "だ", ("助動詞-ダ", "copula", None)),
        # 上記以外
        ("読みます", "ます", ("助動詞-マス", "other", None)),
        ("静かです", "です", ("助動詞-デス", "other", None)),
        ("知らぬ", "ぬ", ("助動詞-ヌ", "other", None)),
        ("雨らしい", "らしい", ("助動詞-ラシイ", "other", None)),
        ("死す", "死す", ("文語サ行変格", "other", None)),
    ],
)
def test_conj_type_rows(
    tokenizer: SudachiTokenizer,
    text: str,
    surface: str,
    expected: tuple[str, EndingClass, str | None],
) -> None:
    """expected は(活用型, EndingClass, 五段の行)。"""
    morpheme = _find(tokenizer, text, surface)
    ending_class = ending_class_of(morpheme.pos1, morpheme.conj_type)
    assert (morpheme.conj_type, ending_class, godan_row_of(morpheme.conj_type)) == expected


@pytest.mark.parametrize(
    ("text", "surface", "ending_class"),
    [("猫", "猫", "nominal"), ("静か", "静か", "nominal"), ("猫が", "が", "other")],
)
def test_uninflected_rows(
    tokenizer: SudachiTokenizer, text: str, surface: str, ending_class: EndingClass
) -> None:
    morpheme = _find(tokenizer, text, surface)
    assert ending_class_of(morpheme.pos1, morpheme.conj_type) == ending_class


@pytest.mark.parametrize(
    ("text", "surface", "conj_form", "group"),
    [
        ("消える。", "消える", "終止形-一般", "terminal"),
        ("消える音", "消える", "連体形-一般", "attributive"),
        ("消えた", "消え", "連用形-一般", "renyo"),
        ("書いた", "書い", "連用形-イ音便", "onbin"),
        ("待った", "待っ", "連用形-促音便", "onbin"),
        ("読んだ", "読ん", "連用形-撥音便", "onbin"),
        ("書かない", "書か", "未然形-一般", "mizen"),
        ("勉強させる", "さ", "未然形-サ", "mizen"),
        ("勉強せず", "せ", "未然形-セ", "mizen"),
        ("立派に", "に", "連用形-ニ", "ni"),
        ("書けば", "書け", "仮定形-一般", "conditional"),
        ("消えよう", "消えよう", "意志推量形", "volitional"),
        ("消えろ", "消えろ", "命令形", "other"),
        ("高さ", "高", "語幹-一般", "other"),
        ("美しゅう", "美しゅう", "連用形-ウ音便", "other"),
    ],
)
def test_conj_form_rows(
    tokenizer: SudachiTokenizer, text: str, surface: str, conj_form: str, group: FormGroup
) -> None:
    morpheme = _find(tokenizer, text, surface)
    assert morpheme.conj_form == conj_form
    assert form_group_of(morpheme.conj_form) == group
