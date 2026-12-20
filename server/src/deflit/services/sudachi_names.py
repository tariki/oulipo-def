"""Sudachiの活用型・活用形の名前と、ConjClass・EndingClass・五段の行・Formの判定材料の対応表。

機能設計書「4. 活用の合わせ」の「Sudachiの名前との対応」を1か所に持つ(辞書ビルダーと共有する)。
名前は SudachiDict-core の固定した版のもの。版を上げるときは tests/sudachi/test_sudachi_names.py で
すべての行を確かめる。表を変えたら辞書のバージョンを上げる。
"""

from collections.abc import Mapping
from typing import Final, Literal

from deflit.domain.dictionary import EndingClass
from deflit.domain.token import ConjClass

# 形状詞の後ろの「だ」「な」「に」「で」「だっ」「なら」の活用型(判定詞)
COPULA_CONJ_TYPE: Final = "助動詞-ダ"
# 「た」と濁った「だ」(「読んだ」)の活用型
PAST_CONJ_TYPE: Final = "助動詞-タ"

_GODAN_PREFIX: Final = "五段-"
_ROW_SUFFIX: Final = "行"
_ICHIDAN_PREFIXES: Final = ("上一段-", "下一段-")
_EXACT_CONJ_CLASSES: Final[Mapping[str, ConjClass]] = {
    "サ行変格": "sahen",
    "カ行変格": "kahen",
    "形容詞": "adjective",
}

# 助動詞の活用型 → EndingClass(EndingClass のみの行)
_AUXILIARY_ENDING_CLASSES: Final[Mapping[str, EndingClass]] = {
    "助動詞-レル": "ichidan",
    "下一段-サ行": "ichidan",
    "助動詞-ナイ": "adjective",
    "助動詞-タイ": "adjective",
    PAST_CONJ_TYPE: "past",
    COPULA_CONJ_TYPE: "copula",
}
_NOMINAL_POS1: Final = frozenset({"名詞", "形状詞"})
_SUFFIX_POS1: Final = "接尾辞"
# 活用しない語の活用型
_NOT_CONJUGATED: Final = "*"

# 活用形を、Formを決める材料の群に分けたもの
FormGroup = Literal[
    "terminal",
    "attributive",
    "renyo",
    "onbin",
    "mizen",
    "ni",
    "conditional",
    "volitional",
    "other",
]
_FORM_GROUPS: Final[Mapping[str, FormGroup]] = {
    "終止形-一般": "terminal",
    "連体形-一般": "attributive",
    "連用形-一般": "renyo",
    "連用形-イ音便": "onbin",
    "連用形-促音便": "onbin",
    "連用形-撥音便": "onbin",
    "未然形-一般": "mizen",
    "未然形-サ": "mizen",
    "未然形-セ": "mizen",
    "連用形-ニ": "ni",
    "仮定形-一般": "conditional",
    "意志推量形": "volitional",
}


def conj_class_of(conj_type: str) -> ConjClass | None:
    """動詞・形容詞の活用型から活用の種類を決める。

    Args:
        conj_type: Sudachiの活用型(例: 「五段-カ行」「下一段-ア行」)。

    Returns:
        活用の種類。表に無い活用型(文語など)はNone(その語は候補にしない)。
    """
    if conj_type.startswith(_GODAN_PREFIX):
        return "godan"
    if conj_type.startswith(_ICHIDAN_PREFIXES):
        return "ichidan"
    return _EXACT_CONJ_CLASSES.get(conj_type)


def godan_row_of(conj_type: str) -> str | None:
    """五段の行(例: 「五段-カ行」→「カ」、「五段-ワア行」→「ワア」)。五段でなければNone。"""
    if not (conj_type.startswith(_GODAN_PREFIX) and conj_type.endswith(_ROW_SUFFIX)):
        return None
    return conj_type.removeprefix(_GODAN_PREFIX).removesuffix(_ROW_SUFFIX)


def ending_class_of(pos1: str, conj_type: str) -> EndingClass:
    """定義文の末尾の形態素から EndingClass を決める(機能設計書「4.」ステップ2)。

    Args:
        pos1: 末尾の形態素の品詞の大分類。
        conj_type: 末尾の形態素の活用型。

    Returns:
        EndingClass。動詞・形容詞で活用型が表に無いもの(文語など)は other。
    """
    # 接尾辞は、活用しないもの(「者」「性」「さま」)を名詞と、活用するもの(「やすい」「めく」)を
    # 形容詞・動詞と同じに扱う(本物の定義文の末尾に約4,000件。2026-12-20に確認)
    if pos1 == _SUFFIX_POS1 and conj_type == _NOT_CONJUGATED:
        return "nominal"
    if pos1 in {"動詞", "形容詞", _SUFFIX_POS1}:
        conj = conj_class_of(conj_type)
        # conj_class_of は adjectival_noun を返さない(形状詞 + 「だ」は活用型からは決まらない)。
        # EndingClass に無い値を型の上でも除くための分岐
        if conj is None or conj == "adjectival_noun":
            return "other"
        return conj
    if pos1 == "助動詞":
        return _AUXILIARY_ENDING_CLASSES.get(conj_type, "other")
    if pos1 in _NOMINAL_POS1:
        return "nominal"
    return "other"


def form_group_of(conj_form: str) -> FormGroup:
    """Sudachiの活用形を、Formを決める材料の群にする。表に無い活用形(命令形・語幹など)は other。"""
    return _FORM_GROUPS.get(conj_form, "other")
