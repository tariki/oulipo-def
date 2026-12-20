"""活用の合わせ(inflector)のテスト。機能設計書「4. 活用の合わせ」ステップ3〜5の表の全行。

Token は手で作る(morph は本物のSudachiの解析と同じ値)。本物のSudachiでの確認は
tests/sudachi/test_inflector.py。
"""

import pytest

from deflit.domain.dictionary import Ending
from deflit.domain.token import Form, MorphInfo, Token, WordInfo, WordPos
from deflit.services.inflector import Inflection, Inflector

COPULA = MorphInfo("助動詞", "だ", "助動詞-ダ")
KAKU = Ending(
    Token(
        "書く", WordInfo("v", 1, conj="godan", base="書く"), MorphInfo("動詞", "書く", "五段-カ行")
    ),
    "godan",
    "カ",
)
YOMU = Ending(
    Token(
        "読む", WordInfo("v", 2, conj="godan", base="読む"), MorphInfo("動詞", "読む", "五段-マ行")
    ),
    "godan",
    "マ",
)
KIERU = Ending(
    Token(
        "消える",
        WordInfo("v", 3, conj="ichidan", base="消える"),
        MorphInfo("動詞", "消える", "下一段-ア行"),
    ),
    "ichidan",
)
GENSHO = Ending(
    Token(
        "減少する",
        WordInfo("v", 4, conj="sahen", base="減少する"),
        MorphInfo("動詞", "する", "サ行変格"),
    ),
    "sahen",
)
UTSUKUSHII = Ending(
    Token(
        "美しい",
        WordInfo("a", 5, conj="adjective", base="美しい"),
        MorphInfo("形容詞", "美しい", "形容詞"),
    ),
    "adjective",
)
SERU = Ending(Token("せる", None, MorphInfo("助動詞", "せる", "下一段-サ行")), "ichidan")
PAST = Ending(Token("た", None, MorphInfo("助動詞", "た", "助動詞-タ")), "past")
PAST_VOICED = Ending(Token("だ", None, MorphInfo("助動詞", "だ", "助動詞-タ")), "past")
COPULA_TEXT = Ending(Token("だ", None, COPULA), "copula")
ODAYAKA = Ending(
    Token(
        "穏やか",
        WordInfo("a", 6, conj="adjectival_noun", base="穏やか", copula=Token("だ", None, COPULA)),
        MorphInfo("形状詞", "穏やか", "*"),
    ),
    "copula",
)
SAMA = Ending(Token("さま", WordInfo("n", None), MorphInfo("名詞", "さま", "*")), "nominal")
KANO = Ending(Token("可能", None, MorphInfo("形状詞", "可能", "*")), "nominal")
NI = Ending(Token("に", None, MorphInfo("助詞", "に", "*")), "other")

TA = Token("た", None, MorphInfo("助動詞", "た", "助動詞-タ"))
DA_PAST = Token("だ", None, MorphInfo("助動詞", "だ", "助動詞-タ"))
TE = Token("て", None, MorphInfo("助詞", "て", "*"))
DE = Token("で", None, MorphInfo("助詞", "で", "*"))
TARI = Token("たり", None, MorphInfo("助詞", "たり", "*"))
BA = Token("ば", None, MorphInfo("助詞", "ば", "*"))
NAI = Token("ない", None, MorphInfo("助動詞", "ない", "助動詞-ナイ"))
NU = Token("ぬ", None, MorphInfo("助動詞", "ぬ", "助動詞-ヌ"))
RERU = Token("れる", None, MorphInfo("助動詞", "れる", "助動詞-レル"))
RARE = Token("られ", None, MorphInfo("助動詞", "られる", "助動詞-レル"))
SASERU = Token("させる", None, MorphInfo("助動詞", "させる", "下一段-サ行"))
SE = Token("せ", None, MorphInfo("助動詞", "せる", "下一段-サ行"))
KOTO = Token("こと", None, MorphInfo("名詞", "こと", "*"))

INFLECTOR = Inflector()


def _target(form: Form, pos: WordPos = "a", conj: str = "adjective") -> WordInfo:
    return WordInfo(pos, 9, form=form, conj=conj, base="元の語")  # type: ignore[arg-type]


def _inflect(
    ending: Ending | None, form: Form, next_token: Token | None = None, **target: str
) -> Inflection | None:
    return INFLECTOR.inflect(ending, _target(form, **target), next_token)  # type: ignore[arg-type]


def _surface(result: Inflection | None) -> str | None:
    if result is None:
        return None
    return "".join(
        t.surface + (t.word.copula.surface if t.word and t.word.copula else "")
        for t in result.tokens
    )


# 機能設計書「ステップ3」の表(元の語は形容詞。nominal を使えるため)。列: 動詞型・形容詞・
# past・copula・nominal(「だ」を補う)
TABLE: list[tuple[Form, tuple[str | None, str | None, str | None, str | None, str | None]]] = [
    ("terminal", ("書く", "美しい", "た", "だ", "さまだ")),
    ("attributive", ("書く", "美しい", "た", "な", "さまの")),
    ("continuative", ("書き", "美しく", None, "で", "さまで")),
    ("te_ta", ("書い", "美しかっ", None, "だっ", "さまだっ")),
    ("adj_te", ("書いて", "美しくて", None, "で", "さまで")),
    ("negative", ("書か", "美しく", None, "で", "さまで")),
    ("passive_causative", ("書か", None, None, None, None)),
    ("conditional", ("書け", "美しけれ", "たら", "なら", "さまなら")),
    ("volitional", ("書こう", None, None, None, None)),
    ("adverbial", ("書くように", "美しく", None, "に", "さまに")),
    ("adj_negative", ("書か", "美しく", None, "で", "さまで")),
    ("unsupported", (None, None, None, None, None)),
]


@pytest.mark.parametrize(("form", "row"), TABLE, ids=[f for f, _ in TABLE])
def test_inflection_table(
    form: Form, row: tuple[str | None, str | None, str | None, str | None, str | None]
) -> None:
    endings = (KAKU, UTSUKUSHII, PAST, COPULA_TEXT, SAMA)
    assert tuple(_surface(_inflect(e, form)) for e in endings) == row


@pytest.mark.parametrize("form", [f for f, _ in TABLE])
def test_verb_target_cannot_use_nominal(form: Form) -> None:
    assert _inflect(SAMA, form, pos="v", conj="godan") is None


@pytest.mark.parametrize("form", [f for f, _ in TABLE])
def test_other_and_missing_endings_cannot_inflect(form: Form) -> None:
    assert _inflect(NI, form) is None
    assert _inflect(None, form) is None


def test_target_without_form_cannot_inflect() -> None:
    assert INFLECTOR.inflect(KAKU, WordInfo("v", 1, conj="godan", base="書く"), None) is None


@pytest.mark.parametrize(
    ("ending", "form", "expected"),
    [
        (KIERU, "adverbial", "消えるように"),
        (GENSHO, "passive_causative", "減少さ"),
        (GENSHO, "negative", "減少し"),
        (SERU, "conditional", "せれ"),  # 助動詞「せる」は一段と同じ活用
        (PAST_VOICED, "conditional", "だら"),
        (ODAYAKA, "attributive", "穏やかな"),
        (ODAYAKA, "adverbial", "穏やかに"),
        (KANO, "attributive", "可能な"),  # テキストの形状詞の後ろは判定詞の「な」
        (KANO, "adverbial", "可能に"),
    ],
)
def test_other_ending_kinds(ending: Ending, form: Form, expected: str) -> None:
    assert _surface(_inflect(ending, form)) == expected


def test_unexpected_ending_surface_cannot_inflect() -> None:
    # 五段の行と表記の最後の字が合わない(辞書の不備)
    broken = Ending(KAKU.token, "godan", "マ")
    assert _inflect(broken, "terminal") is None


def test_te_ta_keeps_unrelated_next_token() -> None:
    result = _inflect(YOMU, "te_ta", KOTO)
    assert result is not None
    assert result.next_token is None


def test_supplied_copula_morphs_match_sudachi() -> None:
    # 名詞の後ろの「の」「に」は助詞、それ以外は判定詞(本物のSudachiの解析)
    attributive = _inflect(SAMA, "attributive")
    adverbial = _inflect(SAMA, "adverbial")
    continuative = _inflect(SAMA, "continuative")
    assert attributive is not None
    assert adverbial is not None
    assert continuative is not None
    assert attributive.tokens[1].morph == MorphInfo("助詞", "の", "*")
    assert adverbial.tokens[1].morph == MorphInfo("助詞", "に", "*")
    assert continuative.tokens[1].morph == COPULA
    assert attributive.tokens[0] == SAMA.token  # 名詞はそのまま


# --- ステップ4: 後ろの語の付け替え ---


@pytest.mark.parametrize(
    ("ending", "next_token", "expected"),
    [
        (YOMU, TA, DA_PAST),  # 消えた → 読んだ
        (YOMU, TE, DE),
        (YOMU, TARI, Token("だり", None, MorphInfo("助詞", "だり", "*"))),
        (KIERU, DA_PAST, TA),  # 読んだ → 消えた
        (KIERU, DE, TE),
        (UTSUKUSHII, DA_PAST, TA),  # 読んだ → 美しかった
        (ODAYAKA, DA_PAST, TA),
        (SAMA, DA_PAST, TA),
        (KIERU, TA, None),  # 濁りが同じなら付け替えない
        (YOMU, DA_PAST, None),
        (
            YOMU,
            Token("たら", None, MorphInfo("助動詞", "た", "助動詞-タ")),
            Token("だら", None, MorphInfo("助動詞", "だ", "助動詞-タ")),
        ),
    ],
)
def test_te_ta_revoices_next_token(
    ending: Ending, next_token: Token, expected: Token | None
) -> None:
    result = _inflect(ending, "te_ta", next_token)
    assert result is not None
    assert result.next_token == expected
    assert not result.drop_next


@pytest.mark.parametrize(
    ("ending", "next_token", "expected"),
    [
        (
            KAKU,
            RARE,
            Token("れ", None, MorphInfo("助動詞", "れる", "助動詞-レル")),
        ),  # 食べられ → 書かれ
        (KAKU, SASERU, Token("せる", None, MorphInfo("助動詞", "せる", "下一段-サ行"))),
        (GENSHO, SASERU, Token("せる", None, MorphInfo("助動詞", "せる", "下一段-サ行"))),
        (
            KIERU,
            RERU,
            Token("られる", None, MorphInfo("助動詞", "られる", "助動詞-レル")),
        ),  # 読まれる → 消えられる
        (KIERU, SE, Token("させ", None, MorphInfo("助動詞", "させる", "下一段-サ行"))),
        (SERU, RERU, Token("られる", None, MorphInfo("助動詞", "られる", "助動詞-レル"))),
        (KAKU, RERU, None),  # 長さが合っていれば付け替えない
        (KIERU, RARE, None),
    ],
)
def test_passive_causative_swaps_next_token(
    ending: Ending, next_token: Token, expected: Token | None
) -> None:
    result = _inflect(ending, "passive_causative", next_token, pos="v", conj="ichidan")
    assert result is not None
    assert result.next_token == expected


@pytest.mark.parametrize(
    ("ending", "drop"),
    [(PAST, True), (COPULA_TEXT, True), (SAMA, True), (KAKU, False), (UTSUKUSHII, False)],
)
def test_conditional_drops_ba(ending: Ending, drop: bool) -> None:
    result = _inflect(ending, "conditional", BA)
    assert result is not None
    assert (result.next_token, result.drop_next) == (None, drop)


def test_adj_te_drops_te_after_adjective() -> None:
    # 早くて → 急いで(元の語が形容詞なら、後ろの「て」を除く)
    result = _inflect(KAKU, "adj_te", TE)
    assert result is not None
    assert result.drop_next
    assert _surface(result) == "書いて"


def test_adj_te_keeps_next_after_adjectival_noun() -> None:
    # 静かで、 → 書いて、(形状詞の後ろには「て」が無い)
    comma = Token("、", None, MorphInfo("補助記号", "、", "*"))
    result = _inflect(KAKU, "adj_te", comma, conj="adjectival_noun")
    assert result is not None
    assert not result.drop_next


def test_adj_te_with_voiced_onbin_adds_de() -> None:
    result = _inflect(YOMU, "adj_te")
    assert result is not None
    assert [t.surface for t in result.tokens] == ["読ん", "で"]


@pytest.mark.parametrize(("next_token", "expected"), [(NU, "減少せ"), (NAI, "減少し")])
def test_sahen_negative_before_nu(next_token: Token, expected: str) -> None:
    assert _surface(_inflect(GENSHO, "negative", next_token, pos="v", conj="godan")) == expected


# --- ステップ5: 次の段での form ---


@pytest.mark.parametrize(
    ("ending", "form", "next_token", "expected"),
    [
        (KIERU, "adverbial", None, "attributive"),  # 消えるように: 「よう」の前は連体形
        (KAKU, "adj_te", None, "te_ta"),  # 書いて
        (UTSUKUSHII, "adj_te", TE, "adj_te"),  # 美しくて(元の「て」は除く)
        (UTSUKUSHII, "negative", NAI, "adj_negative"),  # 美しくない
        (UTSUKUSHII, "continuative", None, "adverbial"),  # 美しく、
        (KAKU, "te_ta", TA, "te_ta"),
        (KAKU, "negative", NAI, "negative"),
        (KIERU, "passive_causative", RERU, "passive_causative"),  # 消えられる
        (KAKU, "terminal", None, "terminal"),
        (KAKU, "attributive", KOTO, "attributive"),
        (KAKU, "conditional", BA, "conditional"),
        (KAKU, "volitional", None, "volitional"),
        (ODAYAKA, "attributive", KOTO, "attributive"),  # 形状詞の語は copula で決まる
        (ODAYAKA, "adverbial", None, "adverbial"),
        (ODAYAKA, "negative", NAI, "adj_negative"),
    ],
)
def test_next_stage_form(
    ending: Ending, form: Form, next_token: Token | None, expected: Form
) -> None:
    result = _inflect(ending, form, next_token)
    assert result is not None
    word = result.tokens[0].word
    assert word is not None
    assert word.form == expected


def test_text_ending_has_no_form_and_keeps_morph() -> None:
    result = _inflect(SERU, "te_ta", TA)
    assert result is not None
    assert result.tokens == (Token("せ", None, SERU.token.morph),)


def test_copula_word_keeps_adjectival_noun_surface() -> None:
    result = _inflect(ODAYAKA, "attributive", KOTO)
    assert result is not None
    (token,) = result.tokens
    assert token.surface == "穏やか"
    assert token.word is not None
    assert token.word.copula == Token("な", None, COPULA)


# --- 検証の指摘: 打ち消しの「ない」、「ぬ」「ず」、「は」、名詞の後ろの「の」 ---

NAI_ADJECTIVE = Token("ない", None, MorphInfo("形容詞", "ない", "形容詞"))


def test_adj_negative_to_verb_relabels_nai_as_auxiliary() -> None:
    # 早くない → 書かない(「ない」は形容詞から助動詞になり、「書か」は negative)
    result = _inflect(KAKU, "adj_negative", NAI_ADJECTIVE)
    assert result is not None
    assert result.next_token == NAI
    word = result.tokens[0].word
    assert word is not None
    assert word.form == "negative"


def test_negative_to_adjective_relabels_nai_as_adjective() -> None:
    # 書かない → 美しくない(「ない」は助動詞から形容詞になる)
    result = _inflect(UTSUKUSHII, "negative", NAI, pos="v", conj="godan")
    assert result is not None
    assert result.next_token == NAI_ADJECTIVE
    word = result.tokens[0].word
    assert word is not None
    assert word.form == "adj_negative"


def test_negative_keeps_matching_nai() -> None:
    result = _inflect(KAKU, "negative", NAI, pos="v", conj="godan")
    assert result is not None
    assert result.next_token is None


@pytest.mark.parametrize("ending", [UTSUKUSHII, COPULA_TEXT, SAMA])
def test_negative_before_nu_cannot_use_non_verb_ending(ending: Ending) -> None:
    # 知らぬ → 美しくぬ にしない
    assert _inflect(ending, "negative", NU) is None


def test_adj_negative_before_topic_ha_cannot_use_verb_ending() -> None:
    # 早くはない → 書かはない にしない
    ha = Token("は", None, MorphInfo("助詞", "は", "*"))
    assert _inflect(KAKU, "adj_negative", ha) is None
    assert _inflect(UTSUKUSHII, "adj_negative", ha) is not None


@pytest.mark.parametrize(
    ("previous", "expected"),
    [
        (Token("猫", WordInfo("n", 1), MorphInfo("名詞", "猫", "*")), "の"),
        (Token("者", None, MorphInfo("接尾辞", "者", "*")), "の"),
        (Token("よう", None, MorphInfo("形状詞", "よう", "*")), "な"),  # 「ようだ」→「ような」
        (None, "な"),
    ],
)
def test_copula_text_attributive_after_noun_is_no(previous: Token | None, expected: str) -> None:
    result = INFLECTOR.inflect(COPULA_TEXT, _target("attributive"), KOTO, previous)
    assert _surface(result) == expected
