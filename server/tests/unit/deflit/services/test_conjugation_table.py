"""活用表(conjugation_table)のテスト。機能設計書「4. 活用の合わせ」ステップ3の活用表。

活用形の名前が本物のSudachiと同じかは tests/sudachi/test_conjugation_table.py で確かめる。
"""

import pytest

from deflit.domain.dictionary import EndingClass
from deflit.services.conjugation_table import Conjugated, Slot, conjugate

SLOTS: tuple[Slot, ...] = (
    "terminal",
    "attributive",
    "renyo",
    "onbin",
    "mizen",
    "mizen_passive",
    "mizen_nu",
    "conditional",
    "volitional",
)


def _forms(ending_class: EndingClass, surface: str, row: str | None = None) -> list[str | None]:
    results = [conjugate(ending_class, surface, row, slot) for slot in SLOTS]
    return [None if r is None else r.surface for r in results]


# 五段の行 → 辞書形と、欄ごとの表記(SLOTS の順)
GODAN: list[tuple[str, str, list[str]]] = [
    ("カ", "書く", ["書く", "書く", "書き", "書い", "書か", "書か", "書か", "書け", "書こう"]),
    ("ガ", "泳ぐ", ["泳ぐ", "泳ぐ", "泳ぎ", "泳い", "泳が", "泳が", "泳が", "泳げ", "泳ごう"]),
    ("サ", "話す", ["話す", "話す", "話し", "話し", "話さ", "話さ", "話さ", "話せ", "話そう"]),
    ("タ", "待つ", ["待つ", "待つ", "待ち", "待っ", "待た", "待た", "待た", "待て", "待とう"]),
    ("ナ", "死ぬ", ["死ぬ", "死ぬ", "死に", "死ん", "死な", "死な", "死な", "死ね", "死のう"]),
    ("バ", "飛ぶ", ["飛ぶ", "飛ぶ", "飛び", "飛ん", "飛ば", "飛ば", "飛ば", "飛べ", "飛ぼう"]),
    ("マ", "読む", ["読む", "読む", "読み", "読ん", "読ま", "読ま", "読ま", "読め", "読もう"]),
    ("ラ", "走る", ["走る", "走る", "走り", "走っ", "走ら", "走ら", "走ら", "走れ", "走ろう"]),
    ("ワア", "言う", ["言う", "言う", "言い", "言っ", "言わ", "言わ", "言わ", "言え", "言おう"]),
    (
        "カ",
        "出て行く",
        [
            "出て行く",
            "出て行く",
            "出て行き",
            "出て行っ",
            "出て行か",
            "出て行か",
            "出て行か",
            "出て行け",
            "出て行こう",
        ],
    ),
    ("カ", "いく", ["いく", "いく", "いき", "いっ", "いか", "いか", "いか", "いけ", "いこう"]),
]


@pytest.mark.parametrize(("row", "surface", "expected"), GODAN)
def test_godan_rows(row: str, surface: str, expected: list[str]) -> None:
    assert _forms("godan", surface, row) == expected


@pytest.mark.parametrize(
    ("row", "voiced"),
    [
        ("カ", False),
        ("ガ", True),
        ("サ", False),
        ("タ", False),
        ("ナ", True),
        ("バ", True),
        ("マ", True),
        ("ラ", False),
        ("ワア", False),
    ],
)
def test_godan_onbin_voicing(row: str, voiced: bool) -> None:
    surface = {
        "カ": "書く",
        "ガ": "泳ぐ",
        "サ": "話す",
        "タ": "待つ",
        "ナ": "死ぬ",
        "バ": "飛ぶ",
        "マ": "読む",
        "ラ": "走る",
        "ワア": "言う",
    }[row]
    result = conjugate("godan", surface, row, "onbin")
    assert result is not None
    assert result.voiced == voiced


@pytest.mark.parametrize(
    ("ending_class", "surface", "expected"),
    [
        (
            "ichidan",
            "消える",
            ["消える", "消える", "消え", "消え", "消え", "消え", "消え", "消えれ", "消えよう"],
        ),
        ("ichidan", "せる", ["せる", "せる", "せ", "せ", "せ", "せ", "せ", "せれ", "せよう"]),
        (
            "sahen",
            "減少する",
            [
                "減少する",
                "減少する",
                "減少し",
                "減少し",
                "減少し",
                "減少さ",
                "減少せ",
                "減少すれ",
                "減少しよう",
            ],
        ),
        ("kahen", "来る", ["来る", "来る", "来", "来", "来", "来", "来", "来れ", "来よう"]),
        ("kahen", "くる", ["くる", "くる", "き", "き", "こ", "こ", "こ", "くれ", "こよう"]),
        (
            "kahen",
            "やって来る",
            [
                "やって来る",
                "やって来る",
                "やって来",
                "やって来",
                "やって来",
                "やって来",
                "やって来",
                "やって来れ",
                "やって来よう",
            ],
        ),
        (
            "adjective",
            "美しい",
            ["美しい", "美しい", "美しく", "美しかっ", None, None, None, "美しけれ", None],
        ),
        ("adjective", "ない", ["ない", "ない", "なく", "なかっ", None, None, None, "なけれ", None]),
        ("adjective", "いい", ["よい", "よい", "よく", "よかっ", None, None, None, "よけれ", None]),
        (
            "adjective",
            "心地いい",
            [
                "心地よい",
                "心地よい",
                "心地よく",
                "心地よかっ",
                None,
                None,
                None,
                "心地よけれ",
                None,
            ],
        ),
        ("past", "た", ["た", "た", None, None, None, None, None, "たら", None]),
        ("past", "だ", ["だ", "だ", None, None, None, None, None, "だら", None]),
        ("copula", "だ", ["だ", "な", "で", "だっ", None, None, None, "なら", None]),
    ],
)
def test_fixed_tables(ending_class: EndingClass, surface: str, expected: list[str | None]) -> None:
    assert _forms(ending_class, surface) == expected


@pytest.mark.parametrize(
    ("ending_class", "surface", "row"),
    [
        ("godan", "書く", "マ"),  # 行と最後の字が合わない
        ("godan", "書く", None),
        ("godan", "書く", "ヤ"),
        ("ichidan", "消えた", None),
        ("sahen", "感ずる", None),
        ("kahen", "来た", None),
        ("adjective", "静か", None),
        ("copula", "です", None),
        ("nominal", "さま", None),
        ("other", "に", None),
    ],
)
def test_unexpected_surface_is_none(
    ending_class: EndingClass, surface: str, row: str | None
) -> None:
    assert conjugate(ending_class, surface, row, "terminal") is None


def test_conj_form_names() -> None:
    assert conjugate("godan", "読む", "マ", "onbin") == Conjugated(
        "読ん", "連用形-撥音便", voiced=True
    )
    assert conjugate("sahen", "減少する", None, "mizen_passive") == Conjugated(
        "減少さ", "未然形-サ"
    )
    assert conjugate("copula", "だ", None, "attributive") == Conjugated("な", "連体形-一般")
    assert conjugate("past", "だ", None, "conditional") == Conjugated("だら", "仮定形-一般")


@pytest.mark.parametrize(
    ("surface", "row", "slot"),
    [
        ("ある", "ラ", "mizen"),  # 「ある」の打ち消しは「ない」(「あらない」にしない)
        ("ある", "ラ", "mizen_nu"),
        ("問う", "ワア", "onbin"),  # ウ音便(「問うて」)
        ("乞う", "ワア", "onbin"),
        ("ゆく", "カ", "onbin"),
    ],
)
def test_godan_exceptions_cannot_conjugate(surface: str, row: str, slot: Slot) -> None:
    assert conjugate("godan", surface, row, slot) is None


def test_aru_other_forms_still_work() -> None:
    assert _forms("godan", "ある", "ラ")[:4] == ["ある", "ある", "あり", "あっ"]
