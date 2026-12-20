import pytest

from deflit.domain.dictionary import EndingClass
from deflit.domain.token import ConjClass
from deflit.services.sudachi_names import (
    FormGroup,
    conj_class_of,
    ending_class_of,
    form_group_of,
    godan_row_of,
)


@pytest.mark.parametrize(
    ("conj_type", "expected"),
    [
        ("五段-カ行", "godan"),
        ("五段-ワア行", "godan"),
        ("上一段-カ行", "ichidan"),
        ("下一段-ア行", "ichidan"),
        ("サ行変格", "sahen"),
        ("カ行変格", "kahen"),
        ("形容詞", "adjective"),
        ("文語サ行変格", None),
        ("助動詞-マス", None),
        ("*", None),
    ],
)
def test_conj_class_of(conj_type: str, expected: ConjClass | None) -> None:
    assert conj_class_of(conj_type) == expected


@pytest.mark.parametrize(
    ("conj_type", "expected"),
    [
        ("五段-カ行", "カ"),
        ("五段-ワア行", "ワア"),
        ("下一段-カ行", None),
        ("サ行変格", None),
    ],
)
def test_godan_row_of(conj_type: str, expected: str | None) -> None:
    assert godan_row_of(conj_type) == expected


@pytest.mark.parametrize(
    ("pos1", "conj_type", "expected"),
    [
        ("動詞", "五段-カ行", "godan"),
        ("動詞", "下一段-サ行", "ichidan"),
        ("動詞", "サ行変格", "sahen"),
        ("動詞", "カ行変格", "kahen"),
        ("動詞", "文語サ行変格", "other"),
        ("形容詞", "形容詞", "adjective"),
        ("助動詞", "下一段-サ行", "ichidan"),
        ("助動詞", "助動詞-レル", "ichidan"),
        ("助動詞", "助動詞-ナイ", "adjective"),
        ("助動詞", "助動詞-タイ", "adjective"),
        ("助動詞", "助動詞-タ", "past"),
        ("助動詞", "助動詞-ダ", "copula"),
        ("助動詞", "助動詞-マス", "other"),
        ("助動詞", "助動詞-デス", "other"),
        ("助動詞", "助動詞-ヌ", "other"),
        ("名詞", "*", "nominal"),
        ("形状詞", "*", "nominal"),
        ("接尾辞", "*", "nominal"),  # 「者」「性」
        ("接尾辞", "形容詞", "adjective"),  # 「やすい」「っぽい」
        ("接尾辞", "五段-カ行", "godan"),  # 「めく」
        ("接尾辞", "文語四段-カ行", "other"),
        ("助詞", "*", "other"),
    ],
)
def test_ending_class_of(pos1: str, conj_type: str, expected: EndingClass) -> None:
    assert ending_class_of(pos1, conj_type) == expected


@pytest.mark.parametrize(
    ("conj_form", "expected"),
    [
        ("終止形-一般", "terminal"),
        ("連体形-一般", "attributive"),
        ("連用形-一般", "renyo"),
        ("連用形-イ音便", "onbin"),
        ("連用形-促音便", "onbin"),
        ("連用形-撥音便", "onbin"),
        ("未然形-一般", "mizen"),
        ("未然形-サ", "mizen"),
        ("未然形-セ", "mizen"),
        ("連用形-ニ", "ni"),
        ("仮定形-一般", "conditional"),
        ("意志推量形", "volitional"),
        ("命令形", "other"),
        ("語幹-一般", "other"),
        ("連用形-ウ音便", "other"),
    ],
)
def test_form_group_of(conj_form: str, expected: FormGroup) -> None:
    assert form_group_of(conj_form) == expected
