"""語の抽出の動詞・形容詞(機能設計書「1. 語の抽出」ステップ3〜5)を、本物のSudachiで確かめる。

活用型・活用形の名前に依存するため、FakeTokenizer ではなく本物のSudachiを使う。
"""

import random
from collections.abc import Iterable

import pytest

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.domain.token import ConjClass, Form, Token, WordPos
from deflit.services.word_extractor import WordExtractor
from fixtures.lemma_index import MapLemmaIndex

pytestmark = pytest.mark.sudachi

# (表記, 見出し語, 品詞, Form, ConjClass, base)
WordShape = tuple[str, str | None, WordPos, Form | None, ConjClass | None, str | None]


@pytest.fixture(scope="module")
def tokenizer() -> SudachiTokenizer:
    return SudachiTokenizer()


def _extract(
    tokenizer: SudachiTokenizer, text: str, lexicon: Iterable[tuple[str, WordPos]]
) -> tuple[list[WordShape], tuple[Token, ...]]:
    index = MapLemmaIndex(lexicon)
    tokens = WordExtractor(tokenizer, index).extract(text)
    # 表記(形状詞の語は copula も)をつなげると元に戻る
    joined = "".join(
        t.surface + (t.word.copula.surface if t.word and t.word.copula else "") for t in tokens
    )
    assert joined == text
    words = [
        (
            t.surface,
            index.surface_of(t.word.lemma_id),
            t.word.pos,
            t.word.form,
            t.word.conj,
            t.word.base,
        )
        for t in tokens
        if t.word is not None
    ]
    return words, tokens


def test_verb_with_past(tokenizer: SudachiTokenizer) -> None:
    words, tokens = _extract(tokenizer, "猫が消えた。", [("猫", "n"), ("消える", "v")])
    assert words == [
        ("猫", "猫", "n", None, None, None),
        ("消え", "消える", "v", "te_ta", "ichidan", "消える"),
    ]
    # テキストの Token は形態素1つ
    assert [t.surface for t in tokens if not t.is_word] == ["が", "た", "。"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("本を読んだ", ("読ん", "読む", "v", "te_ta", "godan", "読む")),
        ("消える音", ("消える", "消える", "v", "attributive", "ichidan", "消える")),
        ("消えない", ("消え", "消える", "v", "negative", "ichidan", "消える")),
        ("読まれる", ("読ま", "読む", "v", "passive_causative", "godan", "読む")),
        ("食べさせる", ("食べ", "食べる", "v", "passive_causative", "ichidan", "食べる")),
        ("消えれば", ("消えれ", "消える", "v", "conditional", "ichidan", "消える")),
        ("消えよう", ("消えよう", "消える", "v", "volitional", "ichidan", "消える")),
        ("消えろ", ("消えろ", "消える", "v", "unsupported", "ichidan", "消える")),
        ("読みます", ("読み", "読む", "v", "continuative", "godan", "読む")),
    ],
)
def test_verb_forms(tokenizer: SudachiTokenizer, text: str, expected: WordShape) -> None:
    lexicon: list[tuple[str, WordPos]] = [("消える", "v"), ("読む", "v"), ("食べる", "v")]
    words, _ = _extract(tokenizer, text, lexicon)
    assert [w for w in words if w[2] == "v"] == [expected]


def test_verb_not_in_dictionary_is_kept_as_word(tokenizer: SudachiTokenizer) -> None:
    words, _ = _extract(tokenizer, "走った", [])
    assert words == [("走っ", None, "v", "te_ta", "godan", "走る")]


def test_verb_lookup_falls_back_to_normalized_form(tokenizer: SudachiTokenizer) -> None:
    # 「はいる」の正規化表記は「入る」
    words, _ = _extract(tokenizer, "部屋にはいる", [("入る", "v")])
    assert words[-1][:3] == ("はいる", "入る", "v")


@pytest.mark.parametrize("text", ["ある", "なる", "して", "行った", "見られる"])
def test_non_independent_verbs_are_text(tokenizer: SudachiTokenizer, text: str) -> None:
    lexicon: list[tuple[str, WordPos]] = [
        ("ある", "v"),
        ("なる", "v"),
        ("行く", "v"),
        ("見る", "v"),
    ]
    words, _ = _extract(tokenizer, text, lexicon)
    assert words == []


def test_classical_conj_type_is_not_candidate(tokenizer: SudachiTokenizer) -> None:
    # 「死す」は文語サ行変格(活用の表に無いため候補にしない)
    words, _ = _extract(tokenizer, "死す", [("死す", "v")])
    assert words == []


def test_compound_verb_in_dictionary(tokenizer: SudachiTokenizer) -> None:
    # 「這い / 出し / た」:「這い」+「出す」が辞書にあれば1語
    words, _ = _extract(tokenizer, "這い出した", [("這い出す", "v"), ("這う", "v")])
    assert words == [("這い出し", "這い出す", "v", "te_ta", "godan", "這い出す")]


def test_compound_verb_not_in_dictionary_falls_back(tokenizer: SudachiTokenizer) -> None:
    # 辞書に無ければ、先頭の動詞だけを候補にする(「始める」は非自立可能なのでテキスト)
    words, tokens = _extract(tokenizer, "読み始める", [("読む", "v"), ("始める", "v")])
    assert words == [("読み", "読む", "v", "continuative", "godan", "読む")]
    assert tokens[-1].surface == "始める"


@pytest.mark.parametrize(
    ("lexicon", "lemma"),
    [([("関与", "v")], "関与"), ([("関与する", "v")], "関与する"), ([("関与", "n")], None)],
)
def test_sahen_verb(
    tokenizer: SudachiTokenizer, lexicon: list[tuple[str, WordPos]], lemma: str | None
) -> None:
    # 名詞の表記 → 「する」を付けた表記の順に品詞 v で引く。名詞としては置き換えない
    words, tokens = _extract(tokenizer, "関与した", lexicon)
    assert words == [("関与し", lemma, "v", "te_ta", "sahen", "関与する")]
    assert tokens[-1].surface == "た"


def test_sahen_verb_with_compound_noun(tokenizer: SudachiTokenizer) -> None:
    # 「情報 / 処理 / する」: 区間の最後の名詞(「情報処理」)の最後の形態素がサ変可能
    words, _ = _extract(tokenizer, "情報処理する", [("情報処理", "n"), ("情報処理", "v")])
    assert words == [("情報処理する", "情報処理", "v", "terminal", "sahen", "情報処理する")]


def test_sahen_noun_without_suru_is_noun(tokenizer: SudachiTokenizer) -> None:
    words, _ = _extract(tokenizer, "関与が", [("関与", "n")])
    assert words == [("関与", "関与", "n", None, None, None)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("美しかった", ("美しかっ", "美しい", "a", "te_ta", "adjective", "美しい")),
        ("早く起きる", ("早く", "早い", "a", "adverbial", "adjective", "早い")),
        ("早くて", ("早く", "早い", "a", "adj_te", "adjective", "早い")),
        ("早くない", ("早く", "早い", "a", "adj_negative", "adjective", "早い")),
        ("美しい花", ("美しい", "美しい", "a", "attributive", "adjective", "美しい")),
    ],
)
def test_adjective_forms(tokenizer: SudachiTokenizer, text: str, expected: WordShape) -> None:
    lexicon: list[tuple[str, WordPos]] = [("美しい", "a"), ("早い", "a")]
    words, _ = _extract(tokenizer, text, lexicon)
    assert words[0] == expected


@pytest.mark.parametrize(
    ("text", "copula", "form"),
    [
        ("立派だ。", "だ", "terminal"),
        ("立派な人", "な", "attributive"),
        ("立派に育つ", "に", "adverbial"),
        ("立派で、", "で", "adj_te"),
        ("立派ではない", "で", "adj_negative"),
        ("立派だった", "だっ", "te_ta"),
        ("立派なら", "なら", "conditional"),
    ],
)
def test_adjectival_noun_with_copula(
    tokenizer: SudachiTokenizer, text: str, copula: str, form: Form
) -> None:
    words, tokens = _extract(tokenizer, text, [("立派", "a")])
    assert words[0] == ("立派", "立派", "a", form, "adjectival_noun", "立派")
    first = tokens[0]
    assert first.word is not None
    assert first.word.copula is not None
    assert first.word.copula.surface == copula
    assert first.word.copula.morph.conj_type == "助動詞-ダ"


@pytest.mark.parametrize(
    ("text", "surfaces"),
    [
        ("立派です", []),  # 「です」が続く形状詞
        ("立派さ", []),  # 「だ」が続かない形状詞
        ("立派", []),  # 文末の形状詞(copula が無い)
        ("よさそうだ", []),  # 非自立可能の形容詞と、助動詞語幹の形状詞
        ("美しくない", ["美しく"]),  # 「ない」は非自立可能の形容詞
    ],
)
def test_adjective_exclusions(tokenizer: SudachiTokenizer, text: str, surfaces: list[str]) -> None:
    lexicon: list[tuple[str, WordPos]] = [
        ("立派", "a"),
        ("よい", "a"),
        ("そう", "a"),
        ("ない", "a"),
        ("美しい", "a"),
    ]
    words, _ = _extract(tokenizer, text, lexicon)
    assert [w[0] for w in words] == surfaces


@pytest.mark.parametrize(
    ("text", "copula", "form"),
    [
        ("静かじゃない", "じゃ", "unsupported"),  # 連用形-融合
        ("静かだろう", "だろう", "volitional"),  # 1形態素の意志推量形
    ],
)
def test_adjectival_noun_with_other_copula_forms(
    tokenizer: SudachiTokenizer, text: str, copula: str, form: Form
) -> None:
    words, tokens = _extract(tokenizer, text, [("静か", "a")])
    assert words[0][3] == form
    assert tokens[0].word is not None
    assert tokens[0].word.copula is not None
    assert tokens[0].word.copula.surface == copula


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # 空白・改行は「直後」に含める(飛ばさない。機能設計書「1.」ステップ5)
        ("勉強 する", [("勉強", "勉強", "n", None, None, None)]),
        ("静か\nだ", []),
        ("読ん で", [("読ん", "読む", "v", "unsupported", "godan", "読む")]),
    ],
)
def test_whitespace_counts_as_following_morpheme(
    tokenizer: SudachiTokenizer, text: str, expected: list[WordShape]
) -> None:
    lexicon: list[tuple[str, WordPos]] = [
        ("勉強", "n"),
        ("勉強", "v"),
        ("静か", "a"),
        ("読む", "v"),
    ]
    words, _ = _extract(tokenizer, text, lexicon)
    assert words == expected


def test_compound_verb_prefers_longest_then_shorter(tokenizer: SudachiTokenizer) -> None:
    # 「走り / 回り / 続ける」: 3形態素の「走り回り続ける」は無く、「走り回る」がある
    words, tokens = _extract(tokenizer, "走り回り続ける", [("走り回る", "v"), ("走る", "v")])
    assert words == [("走り回り", "走り回る", "v", "continuative", "godan", "走り回る")]
    assert tokens[-1].surface == "続ける"


def test_compound_verb_of_three_morphemes(tokenizer: SudachiTokenizer) -> None:
    words, _ = _extract(tokenizer, "走り回り続ける", [("走り回り続ける", "v"), ("走り回る", "v")])
    assert words == [
        ("走り回り続ける", "走り回り続ける", "v", "terminal", "ichidan", "走り回り続ける")
    ]


def test_sahen_prefers_noun_surface_over_suru_form(tokenizer: SudachiTokenizer) -> None:
    # 両方あれば、名詞の表記(「関与」)を品詞 v で引いたものが先
    words, _ = _extract(tokenizer, "関与する", [("関与する", "v"), ("関与", "v")])
    assert words[0][1] == "関与"


def test_non_sahen_noun_followed_by_suru_stays_noun(tokenizer: SudachiTokenizer) -> None:
    # 「猫」はサ変可能でない。「する」は非自立可能の動詞なのでテキスト
    words, tokens = _extract(tokenizer, "猫する", [("猫", "n"), ("猫", "v")])
    assert words == [("猫", "猫", "n", None, None, None)]
    assert tokens[-1].surface == "する"


def test_tokens_always_join_back_to_input(tokenizer: SudachiTokenizer) -> None:
    """性質テスト: 語・記号・空白をでたらめに並べても、表記をつなげると入力に戻る。"""
    pieces = [
        "猫が", "消えた", "、", "。", " ", "\n", "　", "関与", "する", "立派", "な", "だ",
        "読み", "始める", "ＤＮＡ", "🐈", "（", "）", "美しく", "ない", "走り回り", "で", "子ども",
    ]  # fmt: skip
    index = MapLemmaIndex([("猫", "n"), ("消える", "v"), ("関与", "v"), ("立派", "a")])
    extractor = WordExtractor(tokenizer, index)
    rng = random.Random(20261214)
    for _ in range(300):
        text = "".join(rng.choices(pieces, k=rng.randint(0, 12)))
        tokens = extractor.extract(text)
        joined = "".join(
            t.surface + (t.word.copula.surface if t.word and t.word.copula else "") for t in tokens
        )
        assert joined == text
