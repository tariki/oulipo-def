"""活用の種類ごとの語尾の表(活用表)。

機能設計書「4. 活用の合わせ」ステップ3の「活用表」。定義文の末尾の語(辞書形)を、欄(Slot)ごとの
語形にする。表はデータとして持つ(docs/development-guidelines.md「活用表」)。活用形の名前は
本物のSudachiで作った語形を解析したときの名前(tests/sudachi/test_conjugation_table.py で全行を
確かめる)。辞書ビルダーとは共有しない(実行時の活用にだけ使う)。
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

from deflit.domain.dictionary import EndingClass

# 活用の欄。mizen_passive は「れる」「せる」の前(サ変は「さ」)、mizen_nu は「ぬ」「ず」の前
# (サ変は「せ」)。それ以外の活用の種類では mizen と同じ
Slot = Literal[
    "terminal",
    "attributive",
    "renyo",
    "onbin",
    "mizen",
    "mizen_passive",
    "mizen_nu",
    "conditional",
    "volitional",
]


@dataclass(frozen=True, slots=True)
class Conjugated:
    """活用させた語形。

    Attributes:
        surface: 表記。
        conj_form: Sudachiの活用形の名前(例: 「連用形-撥音便」)。次の段の Form を決めるのに使う。
        voiced: 後ろの「た」「て」が濁るか(撥音便とガ行のイ音便)。
    """

    surface: str
    conj_form: str
    voiced: bool = False


# 欄 → (語尾, 活用形の名前)。語尾は語幹(下の _STEM_SUFFIX を除いた部分)の後ろに付ける
SlotTable = Mapping[Slot, tuple[str, str]]

_TERMINAL: Final = "終止形-一般"
_ATTRIBUTIVE: Final = "連体形-一般"
_RENYO: Final = "連用形-一般"
_MIZEN: Final = "未然形-一般"
_CONDITIONAL: Final = "仮定形-一般"
_VOLITIONAL: Final = "意志推量形"

# 五段の行 → あ・い・う・え・お段の字
_GODAN_ROWS: Final[Mapping[str, str]] = {
    "カ": "かきくけこ",
    "ガ": "がぎぐげご",
    "サ": "さしすせそ",
    "タ": "たちつてと",
    "ナ": "なにぬねの",
    "バ": "ばびぶべぼ",
    "マ": "まみむめも",
    "ラ": "らりるれろ",
    "ワア": "わいうえお",
}
# 五段の行 → 音便(語尾, 活用形の名前, 濁るか)。サ行は音便が無く、連用形のまま
_GODAN_ONBIN: Final[Mapping[str, tuple[str, str, bool]]] = {
    "カ": ("い", "連用形-イ音便", False),
    "ガ": ("い", "連用形-イ音便", True),
    "サ": ("し", _RENYO, False),
    "タ": ("っ", "連用形-促音便", False),
    "ナ": ("ん", "連用形-撥音便", True),
    "バ": ("ん", "連用形-撥音便", True),
    "マ": ("ん", "連用形-撥音便", True),
    "ラ": ("っ", "連用形-促音便", False),
    "ワア": ("っ", "連用形-促音便", False),
}
# 「行く」の例外(カ行だがイ音便ではなく促音便)。表記の末尾か辞書形で見分ける
_IKU_SURFACES: Final = ("行く", "逝く")
_IKU_DICTIONARY_FORMS: Final = frozenset({"いく", "行く", "逝く"})
# 音便が表と違い、合わせられない語(「問うて」「乞うて」はウ音便。「ゆく」の音便は決まらない)
_NO_ONBIN_SURFACES: Final = ("問う", "乞う", "ゆく")
# 未然形が使えない語(「ある」の打ち消しは「ない」で、「あらない」にならない)
_NO_MIZEN_SURFACES: Final = ("ある", "有る", "在る")
_MIZEN_SLOTS: Final = frozenset({"mizen", "mizen_passive", "mizen_nu"})

_ICHIDAN: Final[SlotTable] = {
    "terminal": ("る", _TERMINAL),
    "attributive": ("る", _ATTRIBUTIVE),
    "renyo": ("", _RENYO),
    "onbin": ("", _RENYO),
    "mizen": ("", _MIZEN),
    "mizen_passive": ("", _MIZEN),
    "mizen_nu": ("", _MIZEN),
    "conditional": ("れ", _CONDITIONAL),
    "volitional": ("よう", _VOLITIONAL),
}
_SAHEN: Final[SlotTable] = {
    "terminal": ("する", _TERMINAL),
    "attributive": ("する", _ATTRIBUTIVE),
    "renyo": ("し", _RENYO),
    "onbin": ("し", _RENYO),
    "mizen": ("し", _MIZEN),
    "mizen_passive": ("さ", "未然形-サ"),
    "mizen_nu": ("せ", "未然形-セ"),
    "conditional": ("すれ", _CONDITIONAL),
    "volitional": ("しよう", _VOLITIONAL),
}
# カ変は漢字(「来る」)とかな(「くる」)で語尾が違う
_KAHEN_KANJI: Final[SlotTable] = {
    "terminal": ("来る", _TERMINAL),
    "attributive": ("来る", _ATTRIBUTIVE),
    "renyo": ("来", _RENYO),
    "onbin": ("来", _RENYO),
    "mizen": ("来", _MIZEN),
    "mizen_passive": ("来", _MIZEN),
    "mizen_nu": ("来", _MIZEN),
    "conditional": ("来れ", _CONDITIONAL),
    "volitional": ("来よう", _VOLITIONAL),
}
_KAHEN_KANA: Final[SlotTable] = {
    "terminal": ("くる", _TERMINAL),
    "attributive": ("くる", _ATTRIBUTIVE),
    "renyo": ("き", _RENYO),
    "onbin": ("き", _RENYO),
    "mizen": ("こ", _MIZEN),
    "mizen_passive": ("こ", _MIZEN),
    "mizen_nu": ("こ", _MIZEN),
    "conditional": ("くれ", _CONDITIONAL),
    "volitional": ("こよう", _VOLITIONAL),
}
# 形容詞(助動詞「ない」「たい」と、形容詞と同じ活用の接尾辞も)。未然形・意志推量形は使わない
_ADJECTIVE: Final[SlotTable] = {
    "terminal": ("い", _TERMINAL),
    "attributive": ("い", _ATTRIBUTIVE),
    "renyo": ("く", _RENYO),
    "onbin": ("かっ", "連用形-促音便"),
    "conditional": ("けれ", _CONDITIONAL),
}
# 助動詞「た」(濁った「だ」は先頭の字を濁らせる)。終止・連体・仮定だけ
_PAST: Final[SlotTable] = {
    "terminal": ("た", _TERMINAL),
    "attributive": ("た", _ATTRIBUTIVE),
    "conditional": ("たら", _CONDITIONAL),
}
# 判定詞「だ」。連用形-ニ(「に」)は欄に無いため、別の関数で作る
_COPULA: Final[SlotTable] = {
    "terminal": ("だ", _TERMINAL),
    "attributive": ("な", _ATTRIBUTIVE),
    "renyo": ("で", _RENYO),
    "onbin": ("だっ", "連用形-促音便"),
    "conditional": ("なら", _CONDITIONAL),
}
COPULA_NI: Final = Conjugated("に", "連用形-ニ")


def _godan_table(kana: str) -> SlotTable:
    """五段の1行の欄の表(音便を除く)。kana は あ・い・う・え・お段の字。"""
    return {
        "terminal": (kana[2], _TERMINAL),
        "attributive": (kana[2], _ATTRIBUTIVE),
        "renyo": (kana[1], _RENYO),
        "mizen": (kana[0], _MIZEN),
        "mizen_passive": (kana[0], _MIZEN),
        "mizen_nu": (kana[0], _MIZEN),
        "conditional": (kana[3], _CONDITIONAL),
        "volitional": (kana[4] + "う", _VOLITIONAL),
    }


_GODAN_TABLES: Final[Mapping[str, SlotTable]] = {
    row: _godan_table(kana) for row, kana in _GODAN_ROWS.items()
}

# 活用の種類 → (辞書形の語尾, 欄の表)。辞書形の表記がこの語尾で終わらなければ活用させない
_FIXED_TABLES: Final[Mapping[EndingClass, tuple[str, SlotTable]]] = {
    "ichidan": ("る", _ICHIDAN),
    "sahen": ("する", _SAHEN),
    "adjective": ("い", _ADJECTIVE),
    "past": ("た", _PAST),
    "copula": ("だ", _COPULA),
}
_VOICED_PAST: Final = "だ"
_GOOD: Final = ("いい", "よい")  # 「いい」は「よい」として活用させる(「よく」「よかっ」)


def conjugate(
    ending_class: EndingClass, surface: str, godan_row: str | None, slot: Slot
) -> Conjugated | None:
    """辞書形の表記を、欄の語形にする。

    Args:
        ending_class: 末尾の種類(活用の種類)。
        surface: 辞書形の表記(例: 「消える」「減少する」「美しい」「た」「だ」)。
        godan_row: 五段の行。godan のときだけ。
        slot: 欄。

    Returns:
        語形。その種類にその欄が無い、または表記が想定の語尾で終わらないときはNone。
    """
    if ending_class == "godan":
        return _godan(surface, godan_row, slot)
    if ending_class == "kahen":
        return _kahen(surface, slot)
    if ending_class == "past" and surface.endswith(_VOICED_PAST):
        # 濁った過去の「だ」(「読んだ」)は、「た」の表を濁らせて使う
        base = _from_table(surface[:-1] + "た", "た", _PAST, slot)
        return None if base is None else Conjugated("だ" + base.surface[1:], base.conj_form)
    if ending_class == "adjective" and surface.endswith(_GOOD[0]):
        surface = surface.removesuffix(_GOOD[0]) + _GOOD[1]
    fixed = _FIXED_TABLES.get(ending_class)
    if fixed is None:
        return None
    suffix, table = fixed
    return _from_table(surface, suffix, table, slot)


def _from_table(surface: str, suffix: str, table: SlotTable, slot: Slot) -> Conjugated | None:
    if not surface.endswith(suffix) or slot not in table:
        return None
    ending, conj_form = table[slot]
    return Conjugated(surface.removesuffix(suffix) + ending, conj_form)


def _godan(surface: str, row: str | None, slot: Slot) -> Conjugated | None:
    table = _GODAN_TABLES.get(row) if row is not None else None
    if row is None or table is None or not surface.endswith(table["terminal"][0]):
        return None
    if slot in _MIZEN_SLOTS and surface.endswith(_NO_MIZEN_SURFACES):
        return None
    stem = surface[:-1]
    if slot == "onbin":
        if surface.endswith(_NO_ONBIN_SURFACES):
            return None
        ending, conj_form, voiced = _GODAN_ONBIN[row]
        if surface.endswith(_IKU_SURFACES) or surface in _IKU_DICTIONARY_FORMS:
            ending, conj_form = "っ", "連用形-促音便"
        return Conjugated(stem + ending, conj_form, voiced)
    ending, conj_form = table[slot]
    return Conjugated(stem + ending, conj_form)


def _kahen(surface: str, slot: Slot) -> Conjugated | None:
    # 複合動詞(「やって来る」)も、末尾の「来る」「くる」だけを活用させる
    for suffix, table in (("来る", _KAHEN_KANJI), ("くる", _KAHEN_KANA)):
        if surface.endswith(suffix):
            ending, conj_form = table[slot]
            return Conjugated(surface.removesuffix(suffix) + ending, conj_form)
    return None
