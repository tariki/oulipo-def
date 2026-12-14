"""機能設計書「4. 活用の合わせ」ステップ1の表のすべての行。直後の語は本物のSudachiの名前で作る。"""

import pytest

from deflit.domain.token import ConjClass, Form, MorphInfo
from deflit.services.form_classifier import classify_form


def _aux(dictionary_form: str, conj_type: str) -> MorphInfo:
    return MorphInfo("助動詞", dictionary_form, conj_type)


def _particle(dictionary_form: str) -> MorphInfo:
    return MorphInfo("助詞", dictionary_form, "*")


PERIOD = MorphInfo("補助記号", "。", "*")
COMMA = MorphInfo("補助記号", "、", "*")
NOUN = MorphInfo("名詞", "音", "*")
VERB = MorphInfo("動詞", "起きる", "上一段-カ行")
TA = _aux("た", "助動詞-タ")
VOICED_TA = _aux("だ", "助動詞-タ")  # 「読んだ」の「だ」
NAI = _aux("ない", "助動詞-ナイ")
NAI_ADJECTIVE = MorphInfo("形容詞", "ない", "形容詞")  # 「美しくない」の「ない」


@pytest.mark.parametrize(
    ("conj", "conj_form", "next_morph", "expected"),
    [
        # terminal・attributive
        ("ichidan", "終止形-一般", PERIOD, "terminal"),
        ("ichidan", "終止形-一般", None, "terminal"),
        ("ichidan", "連体形-一般", NOUN, "attributive"),
        # continuative(読点、「ます」「たい」「ながら」など)
        ("ichidan", "連用形-一般", COMMA, "continuative"),
        ("godan", "連用形-一般", _aux("ます", "助動詞-マス"), "continuative"),
        ("godan", "連用形-一般", _aux("たい", "助動詞-タイ"), "continuative"),
        ("godan", "連用形-一般", _particle("ながら"), "continuative"),
        # te_ta(音便を含む。濁った「だ」「で」「だり」を含む。形容詞の連用形-促音便)
        ("ichidan", "連用形-一般", TA, "te_ta"),
        ("godan", "連用形-撥音便", VOICED_TA, "te_ta"),
        ("godan", "連用形-イ音便", _particle("て"), "te_ta"),
        ("godan", "連用形-撥音便", _particle("で"), "te_ta"),
        ("godan", "連用形-イ音便", _particle("たり"), "te_ta"),
        ("godan", "連用形-イ音便", _particle("だり"), "te_ta"),
        ("godan", "連用形-促音便", TA, "te_ta"),
        ("adjective", "連用形-促音便", TA, "te_ta"),
        # negative(「ない」「ぬ」「ず」)
        ("ichidan", "未然形-一般", NAI, "negative"),
        ("godan", "未然形-一般", _aux("ぬ", "助動詞-ヌ"), "negative"),
        ("godan", "未然形-一般", _aux("ず", "助動詞-ヌ"), "negative"),
        ("sahen", "未然形-一般", NAI, "negative"),
        ("kahen", "未然形-一般", NAI, "negative"),
        # passive_causative(一段は「食べさせる」の「食べ」が連用形と付いても直後で決める)
        ("godan", "未然形-一般", _aux("れる", "助動詞-レル"), "passive_causative"),
        ("ichidan", "未然形-一般", _aux("られる", "助動詞-レル"), "passive_causative"),
        ("ichidan", "連用形-一般", _aux("させる", "下一段-サ行"), "passive_causative"),
        ("sahen", "未然形-サ", _aux("せる", "下一段-サ行"), "passive_causative"),
        # conditional・volitional
        ("ichidan", "仮定形-一般", _particle("ば"), "conditional"),
        ("adjective", "意志推量形", None, "volitional"),
        # adverbial(形容詞の「く」、形状詞 + 「に」)
        ("adjective", "連用形-一般", VERB, "adverbial"),
        ("adjectival_noun", "連用形-ニ", VERB, "adverbial"),
        # adj_te(形容詞 + 「て」、形状詞 + 「で」)
        ("adjective", "連用形-一般", _particle("て"), "adj_te"),
        ("adjectival_noun", "連用形-一般", COMMA, "adj_te"),
        # adj_negative(「ない」「は」)
        ("adjective", "連用形-一般", NAI_ADJECTIVE, "adj_negative"),
        ("adjective", "連用形-一般", _particle("は"), "adj_negative"),
        ("adjectival_noun", "連用形-一般", _particle("は"), "adj_negative"),
        ("adjectival_noun", "連用形-一般", NAI_ADJECTIVE, "adj_negative"),
        # 形状詞の copula の各形
        ("adjectival_noun", "終止形-一般", PERIOD, "terminal"),
        ("adjectival_noun", "連体形-一般", NOUN, "attributive"),
        ("adjectival_noun", "連用形-促音便", TA, "te_ta"),
        ("adjectival_noun", "仮定形-一般", None, "conditional"),
        # unsupported(命令形、形容詞の語幹、音便の後ろが「た」「て」でない、未然形の後ろが違う)
        ("ichidan", "命令形", None, "unsupported"),
        ("adjective", "語幹-一般", MorphInfo("接尾辞", "さ", "*"), "unsupported"),
        ("godan", "連用形-促音便", _particle("ちゃ"), "unsupported"),
        ("godan", "未然形-一般", PERIOD, "unsupported"),
        ("adjective", "未然形-一般", _aux("ず", "助動詞-ヌ"), "unsupported"),
        ("godan", "連用形-ウ音便", None, "unsupported"),
        # 文末(直後の語が無い)
        ("godan", "連用形-撥音便", None, "unsupported"),
        ("adjective", "連用形-一般", None, "adverbial"),
    ],
)
def test_classify_form(
    conj: ConjClass, conj_form: str, next_morph: MorphInfo | None, expected: Form
) -> None:
    assert classify_form(conj, conj_form, next_morph) == expected


def test_classify_form_onbin_followed_by_copula_da_is_unsupported() -> None:
    """判定詞の「だ」(活用型 助動詞-ダ)は、濁った「た」(助動詞-タ)と違い「た」として扱わない。"""
    assert classify_form("godan", "連用形-撥音便", _aux("だ", "助動詞-ダ")) == "unsupported"
