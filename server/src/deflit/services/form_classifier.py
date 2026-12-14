"""元の語の活用形(Form)を決める。

機能設計書「4. 活用の合わせ」ステップ1の表の実装。辞書ビルダーと共有する。
変えたら辞書のバージョンを上げる。
"""

from collections.abc import Mapping
from typing import Final

from deflit.domain.token import ConjClass, Form, MorphInfo
from deflit.services.sudachi_names import PAST_CONJ_TYPE, FormGroup, form_group_of

_AUXILIARY: Final = "助動詞"
_PARTICLE: Final = "助詞"
# 「て」「た」の系列の助詞(濁ったものを含む。「読んで」の「で」は辞書形も「で」)
_TE_PARTICLES: Final = frozenset({"て", "で", "たり", "だり"})
_TE: Final = frozenset({"て"})
_TOPIC_HA: Final = frozenset({"は"})
_NEGATIVE_AUXILIARIES: Final = frozenset({"ない", "ぬ", "ず"})
_PASSIVE_CAUSATIVE_AUXILIARIES: Final = frozenset({"れる", "られる", "せる", "させる"})
_VERB_CLASSES: Final = frozenset({"godan", "ichidan", "sahen", "kahen"})
# 活用形だけで決まる群(「連用形-ニ」は形状詞の copula の「に」)
_DIRECT_FORMS: Final[Mapping[FormGroup, Form]] = {
    "terminal": "terminal",
    "attributive": "attributive",
    "conditional": "conditional",
    "volitional": "volitional",
    "ni": "adverbial",
}


def classify_form(conj: ConjClass, conj_form: str, next_morph: MorphInfo | None) -> Form:
    """活用の種類・Sudachiの活用形・直後の語から Form を決める。

    Args:
        conj: 元の語の活用の種類。
        conj_form: 元の語の最後の形態素のSudachiの活用形。形状詞の語は copula の活用形。
        next_morph: 語の直後の形態素。文末ならNone。

    Returns:
        Form。表のどれにも当たらなければ unsupported。
    """
    group = form_group_of(conj_form)
    if group in _DIRECT_FORMS:
        return _DIRECT_FORMS[group]
    if group == "onbin":
        return "te_ta" if _is_te_ta(next_morph) else "unsupported"
    if conj in _VERB_CLASSES and group in {"renyo", "mizen"}:
        return _verb_renyo_or_mizen(group == "renyo", next_morph)
    if group == "renyo" and conj == "adjective":
        return _adjective_renyo(next_morph)
    if group == "renyo" and conj == "adjectival_noun":
        return "adj_negative" if _is_adj_negative(next_morph) else "adj_te"
    return "unsupported"


def _verb_renyo_or_mizen(is_renyo: bool, next_morph: MorphInfo | None) -> Form:
    """動詞の連用形・未然形。一段・サ変・カ変は表記が同じため、直後の語を優先して決める。"""
    if _is_auxiliary_in(next_morph, _NEGATIVE_AUXILIARIES):
        return "negative"
    if _is_auxiliary_in(next_morph, _PASSIVE_CAUSATIVE_AUXILIARIES):
        return "passive_causative"
    if _is_te_ta(next_morph):
        return "te_ta"
    return "continuative" if is_renyo else "unsupported"


def _adjective_renyo(next_morph: MorphInfo | None) -> Form:
    """形容詞の連用形-一般(「く」)。"""
    if _is_particle_in(next_morph, _TE):
        return "adj_te"
    if _is_adj_negative(next_morph):
        return "adj_negative"
    return "adverbial"


def _is_te_ta(m: MorphInfo | None) -> bool:
    """直後が助動詞「た」(「だ」を含む)か、助詞「て」「たり」(濁ったものを含む)。"""
    if m is None:
        return False
    return (m.pos1 == _AUXILIARY and m.conj_type == PAST_CONJ_TYPE) or _is_particle_in(
        m, _TE_PARTICLES
    )


def _is_adj_negative(m: MorphInfo | None) -> bool:
    """直後が「ない」(形容詞,非自立可能 か助動詞)か、助詞「は」。"""
    if m is None:
        return False
    return m.dictionary_form == "ない" or _is_particle_in(m, _TOPIC_HA)


def _is_auxiliary_in(m: MorphInfo | None, forms: frozenset[str]) -> bool:
    return m is not None and m.pos1 == _AUXILIARY and m.dictionary_form in forms


def _is_particle_in(m: MorphInfo | None, forms: frozenset[str]) -> bool:
    return m is not None and m.pos1 == _PARTICLE and m.dictionary_form in forms
