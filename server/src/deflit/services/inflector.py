"""定義文の末尾の語を、置き換える語の活用形に合わせる(Inflector)。

機能設計書「4. 活用の合わせ」ステップ3〜5の実装。合わせ方は表(_RECIPES・_NOMINAL_RECIPES)として
持ち、語形は活用表(conjugation_table.py)で作る。合わせられない組は None を返す(例外にしない。
段の展開が cannot_inflect にする)。辞書ビルダーとは共有しない。
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Final, Literal

from deflit.domain.dictionary import Ending, EndingClass
from deflit.domain.token import Form, MorphInfo, Token, WordInfo
from deflit.services.conjugation_table import COPULA_NI, Conjugated, Slot, conjugate
from deflit.services.form_classifier import classify_form
from deflit.services.sudachi_names import COPULA_CONJ_TYPE, PAST_CONJ_TYPE


@dataclass(frozen=True, slots=True)
class Inflection:
    """活用を合わせた結果。

    Attributes:
        tokens: 差し込む末尾の語(「だ」「ように」「て」を足した場合は複数)。定義文の body の後ろに
            つなげる。
        next_token: 付け替えた後ろの語。付け替えなければNone。
        drop_next: 後ろの語を除くか(「ば」「て」。機能設計書「ステップ4」)。
    """

    tokens: tuple[Token, ...]
    next_token: Token | None = None
    drop_next: bool = False


# 末尾の種類の群(機能設計書「ステップ3」の表の列)
_Group = Literal["verb", "adjective", "past", "copula", "nominal"]
_GROUPS: Final[Mapping[EndingClass, _Group]] = {
    "godan": "verb",
    "ichidan": "verb",
    "sahen": "verb",
    "kahen": "verb",
    "adjective": "adjective",
    "past": "past",
    "copula": "copula",
    "nominal": "nominal",
}
# 後ろに足す語の種類
_Extra = Literal["te", "you_ni"]
# 判定詞の欄の代わりに「に」(連用形-ニ)を使う印
_NI: Final = "ni"


@dataclass(frozen=True, slots=True)
class _Recipe:
    """1つの組の合わせ方。slot が "ni" なら判定詞の「に」。"""

    slot: Slot | Literal["ni"]
    extra: _Extra | None = None


# 機能設計書「4. 活用の合わせ」ステップ3の表(nominal 以外の列)。表に無い組は不可
_RECIPES: Final[Mapping[tuple[Form, _Group], _Recipe]] = {
    ("terminal", "verb"): _Recipe("terminal"),
    ("terminal", "adjective"): _Recipe("terminal"),
    ("terminal", "past"): _Recipe("terminal"),
    ("terminal", "copula"): _Recipe("terminal"),
    ("attributive", "verb"): _Recipe("attributive"),
    ("attributive", "adjective"): _Recipe("attributive"),
    ("attributive", "past"): _Recipe("attributive"),
    ("attributive", "copula"): _Recipe("attributive"),
    ("continuative", "verb"): _Recipe("renyo"),
    ("continuative", "adjective"): _Recipe("renyo"),
    ("continuative", "copula"): _Recipe("renyo"),
    ("te_ta", "verb"): _Recipe("onbin"),
    ("te_ta", "adjective"): _Recipe("onbin"),
    ("te_ta", "copula"): _Recipe("onbin"),
    ("adj_te", "verb"): _Recipe("onbin", extra="te"),
    ("adj_te", "adjective"): _Recipe("renyo", extra="te"),
    ("adj_te", "copula"): _Recipe("renyo"),
    ("negative", "verb"): _Recipe("mizen"),
    ("negative", "adjective"): _Recipe("renyo"),
    ("negative", "copula"): _Recipe("renyo"),
    ("passive_causative", "verb"): _Recipe("mizen_passive"),
    ("conditional", "verb"): _Recipe("conditional"),
    ("conditional", "adjective"): _Recipe("conditional"),
    ("conditional", "past"): _Recipe("conditional"),
    ("conditional", "copula"): _Recipe("conditional"),
    ("volitional", "verb"): _Recipe("volitional"),
    ("adverbial", "verb"): _Recipe("attributive", extra="you_ni"),
    ("adverbial", "adjective"): _Recipe("renyo"),
    ("adverbial", "copula"): _Recipe(_NI),
    ("adj_negative", "verb"): _Recipe("mizen"),
    ("adj_negative", "adjective"): _Recipe("renyo"),
    ("adj_negative", "copula"): _Recipe("renyo"),
}
# nominal の列(「だ」を補う)。形容詞の元の語にだけ使う
_NOMINAL_RECIPES: Final[Mapping[Form, _Recipe]] = {
    "terminal": _Recipe("terminal"),
    "attributive": _Recipe("attributive"),
    "continuative": _Recipe("renyo"),
    "te_ta": _Recipe("onbin"),
    "adj_te": _Recipe("renyo"),
    "negative": _Recipe("renyo"),
    "conditional": _Recipe("conditional"),
    "adverbial": _Recipe(_NI),
    "adj_negative": _Recipe("renyo"),
}

# 足す語の morph は、本物のSudachiでその文を解析したときと同じ値(機能設計書「MorphInfo」)
_COPULA_MORPH: Final = MorphInfo("助動詞", "だ", COPULA_CONJ_TYPE)
_TE: Final = Token("て", None, MorphInfo("助詞", "て", "*"))
_DE: Final = Token("で", None, MorphInfo("助詞", "で", "*"))
_YOU: Final = Token("よう", None, MorphInfo("形状詞", "よう", "*"))
_YOU_NI: Final = Token("に", None, _COPULA_MORPH)
# 名詞・接尾辞の後ろの「の」「に」は助詞(本物のSudachiの解析。「猫の音」「猫に育つ」)
_NOUN_NO: Final = Token("の", None, MorphInfo("助詞", "の", "*"))
_NOUN_NI: Final = Token("に", None, MorphInfo("助詞", "に", "*"))
_ADJECTIVAL_NOUN_POS1: Final = "形状詞"

# 受け身・使役の後ろの語を短くする末尾(五段・サ変)。一段・カ変は長くする
_SHORT_PASSIVE_CLASSES: Final = frozenset({"godan", "sahen"})
_PASSIVE_PAIRS: Final[Mapping[str, str]] = {"られる": "れる", "させる": "せる"}
_NU_FORMS: Final = frozenset({"ぬ", "ず"})
# 「た」と「だ」、「て」と「で」、「たり」と「だり」の先頭の字
_UNVOICED_TO_VOICED: Final[Mapping[str, str]] = {"た": "だ", "て": "で"}
_VOICED_TO_UNVOICED: Final[Mapping[str, str]] = {v: k for k, v in _UNVOICED_TO_VOICED.items()}
_LONG_PASSIVE: Final[Mapping[str, str]] = {v: k for k, v in _PASSIVE_PAIRS.items()}
# form_classifier.py の同名の定数と同じ(あちらは辞書ビルダーと共有するため、ここでは取り込まない)
_TE_PARTICLES: Final = frozenset({"て", "で", "たり", "だり"})
# 「ば」を除く末尾の群(機能設計書「ステップ4」)
_DROP_BA_GROUPS: Final = frozenset({"past", "copula", "nominal"})
_TOPIC_HA: Final = "は"
_NOUN_POS1: Final = frozenset({"名詞", "接尾辞", "代名詞"})
# 打ち消しの「ない」の morph。動詞の未然形の後ろは助動詞、形容詞・判定詞の後ろは形容詞
# (本物のSudachiの解析。「書かない」と「早くない」「静かでない」)
_NAI_AUXILIARY: Final = MorphInfo("助動詞", "ない", "助動詞-ナイ")
_NAI_ADJECTIVE: Final = MorphInfo("形容詞", "ない", "形容詞")
_BA: Final = "ば"


class Inflector:
    """定義文の末尾の語を、元の語の活用形に合わせる。"""

    def inflect(
        self,
        ending: Ending | None,
        target: WordInfo,
        next_token: Token | None,
        previous: Token | None = None,
    ) -> Inflection | None:
        """末尾の語を活用させ、後ろの語の付け替えを決める。

        Args:
            ending: 定義文の末尾の語。定義文が空ならNone。
            target: 置き換える元の語の情報(form・conj・pos を使う)。
            next_token: 元の文で語の直後にある Token。段の終わりならNone。
            previous: 定義文の body の最後の Token(末尾の語の直前)。判定詞「だ」の連体形を、名詞の
                後ろでは「の」にするために使う。body が空ならNone。

        Returns:
            合わせた結果。合わせられない組(機能設計書「ステップ3」の不可、other、unsupported、
            動詞の元の語の nominal)ならNone。
        """
        if ending is None or target.form is None:
            return None
        group = _GROUPS.get(ending.ending_class)
        if group is None:
            return None
        if group == "nominal":
            recipe = _NOMINAL_RECIPES.get(target.form) if target.pos == "a" else None
        else:
            recipe = _RECIPES.get((target.form, group))
        if recipe is None or _unsupported_next(group, target.form, next_token):
            return None
        conjugated = _conjugate(ending, recipe.slot, target.form, next_token)
        if conjugated is None:
            return None
        main, added = _build_tokens(ending, group, recipe, conjugated)
        if _needs_noun_no(ending, recipe, previous):
            # 名詞の後ろの判定詞「だ」の連体形は「の」(「猫だ」→「猫の」。「猫な」にしない)
            main, added = _NOUN_NO, ()
        replaced, drop = _next_change(ending, target, group, conjugated, next_token)
        following = _following_morph(added, replaced, next_token, drop=drop)
        return Inflection(
            tokens=(_with_form(main, conjugated, following), *added),
            next_token=replaced,
            drop_next=drop,
        )


def _conjugate(
    ending: Ending, slot: Slot | Literal["ni"], form: Form, next_token: Token | None
) -> Conjugated | None:
    if ending.ending_class == "nominal" or slot == _NI:
        # 補う「だ」(nominal)と、判定詞の「に」は、判定詞の表で作る
        return COPULA_NI if slot == _NI else conjugate("copula", "だ", None, slot)
    if (
        slot == "mizen"
        and form == "negative"
        and next_token is not None
        and next_token.morph.dictionary_form in _NU_FORMS
    ):
        # 機能設計書「ステップ3」: 後ろが「ぬ」「ず」のときのサ変の未然形は「せ」
        slot = "mizen_nu"
    source = ending.token
    copula = source.word.copula if source.word is not None else None
    surface = copula.surface if copula is not None else source.surface
    return conjugate(ending.ending_class, surface, ending.godan_row, slot)


def _build_tokens(
    ending: Ending, group: _Group, recipe: _Recipe, conjugated: Conjugated
) -> tuple[Token, tuple[Token, ...]]:
    """活用させた末尾の語と、後ろに足す語を作る。form は後で決める。"""
    token = ending.token
    if group == "nominal":
        return token, (_supplied_copula(token, recipe, conjugated),)
    word = token.word
    if word is not None and word.copula is not None:
        copula = replace(word.copula, surface=conjugated.surface)
        main = replace(token, word=replace(word, copula=copula))
    else:
        main = replace(token, surface=conjugated.surface)
    if recipe.extra == "te":
        return main, (_DE if conjugated.voiced else _TE,)
    if recipe.extra == "you_ni":
        return main, (_YOU, _YOU_NI)
    return main, ()


def _supplied_copula(token: Token, recipe: _Recipe, conjugated: Conjugated) -> Token:
    """名詞・形状詞で終わる定義文に補う「だ」(機能設計書「ステップ3」の nominal の列)。"""
    if token.morph.pos1 != _ADJECTIVAL_NOUN_POS1:
        if recipe.slot == "attributive":
            return _NOUN_NO
        if recipe.slot == _NI:
            return _NOUN_NI
    return Token(conjugated.surface, None, _COPULA_MORPH)


def _next_change(
    ending: Ending,
    target: WordInfo,
    group: _Group,
    conjugated: Conjugated,
    next_token: Token | None,
) -> tuple[Token | None, bool]:
    """後ろの語の付け替え(機能設計書「ステップ4」)。(付け替えた語, 後ろの語を除くか)を返す。"""
    if next_token is None:
        return None, False
    form = target.form
    replaced: Token | None = None
    if form == "te_ta":
        replaced = _revoice(next_token, voiced=conjugated.voiced)
    elif form == "passive_causative":
        replaced = _swap_passive(next_token, short=ending.ending_class in _SHORT_PASSIVE_CLASSES)
    elif form in {"negative", "adj_negative"}:
        replaced = _relabel_nai(next_token, verb=group == "verb")
    drop = (
        form == "conditional" and group in _DROP_BA_GROUPS and _is_particle(next_token, _BA)
    ) or (
        # 新しい末尾が「て」「で」まで含むため、元の形容詞の後ろの「て」を除く
        form == "adj_te" and target.conj == "adjective" and _is_particle(next_token, "て")
    )
    return replaced, drop


def _revoice(token: Token, *, voiced: bool) -> Token | None:
    """「た」「て」「たり」系の語の濁りを、新しい末尾に合わせる。変えなければNone。"""
    is_past = token.morph.conj_type == PAST_CONJ_TYPE
    if not (is_past or (token.morph.pos1 == "助詞" and token.surface in _TE_PARTICLES)):
        return None
    head = token.surface[:1]
    if voiced and head in _UNVOICED_TO_VOICED:
        new_head = _UNVOICED_TO_VOICED[head]
    elif not voiced and head in _VOICED_TO_UNVOICED:
        new_head = _VOICED_TO_UNVOICED[head]
    else:
        return None
    surface = new_head + token.surface[1:]
    # 本物のSudachiの辞書形: 過去の「た」「だ」は表記の先頭の字、助詞は表記そのもの
    dictionary_form = new_head if is_past else surface
    return Token(surface, None, replace(token.morph, dictionary_form=dictionary_form))


def _swap_passive(token: Token, *, short: bool) -> Token | None:
    """「れる」と「られる」、「せる」と「させる」を新しい末尾に合わせる。変えなければNone。"""
    dictionary_form = token.morph.dictionary_form
    if short and dictionary_form in _PASSIVE_PAIRS:
        new_form, surface = _PASSIVE_PAIRS[dictionary_form], token.surface[1:]
    elif not short and dictionary_form in _LONG_PASSIVE:
        long_form = _LONG_PASSIVE[dictionary_form]
        new_form, surface = long_form, long_form[0] + token.surface
    else:
        return None
    return Token(surface, None, replace(token.morph, dictionary_form=new_form))


def _relabel_nai(token: Token, *, verb: bool) -> Token | None:
    """打ち消しの「ない」の morph を、新しい末尾に合わせる。変えなければNone。

    「早くない」→「書かない」では、「ない」は形容詞から助動詞になる(逆も)。morph が違うと、
    次の段で「書か」の Form が negative にならない(form_classifier は助動詞の「ない」を見る)。
    """
    if token.morph.dictionary_form != "ない":
        return None
    wanted = _NAI_AUXILIARY if verb else _NAI_ADJECTIVE
    if token.morph.pos1 not in {"助動詞", "形容詞"} or token.morph == wanted:
        return None
    return replace(token, morph=wanted)


def _unsupported_next(group: _Group, form: Form, next_token: Token | None) -> bool:
    """後ろの語のために合わせられない組か(機能設計書「ステップ3」の注記)。"""
    if next_token is None:
        return False
    if form == "negative" and group != "verb":
        # 「知らぬ」「知らず」を形容詞・判定詞に置き換えると「美しくぬ」になる
        return next_token.morph.dictionary_form in _NU_FORMS
    if form == "adj_negative" and group == "verb":
        # 「早くはない」を動詞に置き換えると「書かはない」になる
        return _is_particle(next_token, _TOPIC_HA)
    return False


def _needs_noun_no(ending: Ending, recipe: _Recipe, previous: Token | None) -> bool:
    return (
        ending.ending_class == "copula"
        and ending.token.word is None
        and recipe.slot == "attributive"
        and previous is not None
        and previous.morph.pos1 in _NOUN_POS1
    )


def _is_particle(token: Token, surface: str) -> bool:
    return token.morph.pos1 == "助詞" and token.surface == surface


def _following_morph(
    added: tuple[Token, ...], replaced: Token | None, next_token: Token | None, *, drop: bool
) -> MorphInfo | None:
    """活用させた語の直後に来る語の morph(次の段の Form を決めるため)。"""
    if added:
        return added[0].morph
    if drop or next_token is None:
        return None
    return (replaced or next_token).morph


def _with_form(token: Token, conjugated: Conjugated, following: MorphInfo | None) -> Token:
    """活用させた語の form を、新しい語形と直後の語から決める(機能設計書「ステップ5」)。

    入力文を解析したときと同じ規則(classify_form)で決めるため、次の段で同じ語を置き換えても
    「ように」「て」などが重ならない(例: 「消えるように」の「消える」は attributive)。
    """
    word = token.word
    if word is None or word.conj is None:
        return token
    form = classify_form(word.conj, conjugated.conj_form, following)
    return replace(token, word=replace(word, form=form))
