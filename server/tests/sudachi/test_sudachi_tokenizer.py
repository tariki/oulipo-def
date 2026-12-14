"""本物のSudachi(SudachiTokenizer)が、語の抽出と活用の規則の前提にする情報を返すことを確かめる。

活用の規則はSudachiの活用型・活用形の名前に依存する(docs/architecture.md「リスクと技術的負債」)。
SudachiPy・SudachiDict-core を上げるときは、このテストを必ず通す。活用型・活用形の名前の表
(services/sudachi_names.py)のすべての行のテストは、その表を作る作業で足す。
"""

import threading

import pytest

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.domain.limits import MAX_CHARS

pytestmark = pytest.mark.sudachi

# Sudachi の入力の上限(UTF-8のバイト数)。S+7 が SudachiPy 0.7.0 で確認した値
SUDACHI_MAX_BYTES = 49_149


@pytest.fixture(scope="module")
def tokenizer() -> SudachiTokenizer:
    return SudachiTokenizer()


def _summary(tokenizer: SudachiTokenizer, text: str) -> list[tuple[str, str, str, str, str]]:
    """(表記, 辞書形, 品詞の大分類, 活用型, 活用形) の列。"""
    return [
        (m.surface, m.dictionary_form, m.pos1, m.conj_type, m.conj_form)
        for m in tokenizer.tokenize(text)
    ]


@pytest.mark.parametrize(
    "text",
    ["吾輩は猫である。名前はまだ無い。", "猫 \n　🐈、ＡＢＣ!?", "「立派な」(括弧)", ""],
)
def test_surfaces_join_back_to_input(tokenizer: SudachiTokenizer, text: str) -> None:
    assert "".join(m.surface for m in tokenizer.tokenize(text)) == text


def test_godan_verb_with_voiced_past(tokenizer: SudachiTokenizer) -> None:
    # 撥音便の後ろの「だ」は、辞書形が「だ」で、活用型が「助動詞-タ」
    # (判定詞の「だ」とは活用型で区別する)
    assert _summary(tokenizer, "読んだ") == [
        ("読ん", "読む", "動詞", "五段-マ行", "連用形-撥音便"),
        ("だ", "だ", "助動詞", "助動詞-タ", "終止形-一般"),
    ]


def test_ichidan_verb(tokenizer: SudachiTokenizer) -> None:
    assert _summary(tokenizer, "消えた") == [
        ("消え", "消える", "動詞", "下一段-ア行", "連用形-一般"),
        ("た", "た", "助動詞", "助動詞-タ", "終止形-一般"),
    ]


def test_adjective_with_past(tokenizer: SudachiTokenizer) -> None:
    assert _summary(tokenizer, "美しかった") == [
        ("美しかっ", "美しい", "形容詞", "形容詞", "連用形-促音便"),
        ("た", "た", "助動詞", "助動詞-タ", "終止形-一般"),
    ]


def test_adjectival_noun_with_copula(tokenizer: SudachiTokenizer) -> None:
    # 形状詞の後ろの「な」は判定詞「だ」の連体形
    assert _summary(tokenizer, "立派な人") == [
        ("立派", "立派", "形状詞", "*", "*"),
        ("な", "だ", "助動詞", "助動詞-ダ", "連体形-一般"),
        ("人", "人", "名詞", "*", "*"),
    ]


@pytest.mark.parametrize(
    ("text", "copula", "conj_form"),
    [
        ("立派だ", "だ", "終止形-一般"),
        ("立派に", "に", "連用形-ニ"),
        ("立派で", "で", "連用形-一般"),
        ("立派なら", "なら", "仮定形-一般"),
        ("立派だった", "だっ", "連用形-促音便"),
    ],
)
def test_copula_after_adjectival_noun_has_da_conj_type(
    tokenizer: SudachiTokenizer, text: str, copula: str, conj_form: str
) -> None:
    """形状詞の後ろの助動詞は、活用型「助動詞-ダ」で見分ける(機能設計書「1. 語の抽出」)。"""
    morphemes = tokenizer.tokenize(text)
    assert (morphemes[0].surface, morphemes[0].pos1) == ("立派", "形状詞")
    assert (morphemes[1].surface, morphemes[1].conj_type) == (copula, "助動詞-ダ")
    assert morphemes[1].conj_form == conj_form


def test_voiced_past_is_not_da_conj_type(tokenizer: SudachiTokenizer) -> None:
    # 「読んだ」の「だ」は判定詞ではない(辞書形は同じ「だ」でも、活用型が違う)
    past = tokenizer.tokenize("読んだ")[1]
    assert past.dictionary_form == "だ"
    assert past.conj_type != "助動詞-ダ"


def test_unknown_word_is_oov(tokenizer: SudachiTokenizer) -> None:
    assert any(m.is_oov for m in tokenizer.tokenize("ゔぁゔぃぶ"))


def test_sahen_and_kahen_verbs(tokenizer: SudachiTokenizer) -> None:
    assert _summary(tokenizer, "関与する") == [
        ("関与", "関与", "名詞", "*", "*"),
        ("する", "する", "動詞", "サ行変格", "終止形-一般"),
    ]
    assert _summary(tokenizer, "来た")[0] == ("来", "来る", "動詞", "カ行変格", "連用形-一般")


def test_normalized_form(tokenizer: SudachiTokenizer) -> None:
    (morpheme,) = tokenizer.tokenize("子ども")
    assert (morpheme.normalized_form, morpheme.is_oov) == ("子供", False)


def test_input_up_to_max_chars_is_accepted(tokenizer: SudachiTokenizer) -> None:
    # Given: 入力の上限(2,000文字)の文章
    text = ("吾輩は猫である。名前はまだ無い。" * 200)[:MAX_CHARS]

    # When / Then
    assert "".join(m.surface for m in tokenizer.tokenize(text)) == text


def test_sudachi_input_limit_is_far_above_max_chars(tokenizer: SudachiTokenizer) -> None:
    """入力文と定義文を分割しない前提(機能設計書「1. 語の抽出」ステップ1)を確かめる。"""
    # 2,000文字をすべて4バイトの文字で書いても、Sudachiの上限に収まる
    assert MAX_CHARS * 4 < SUDACHI_MAX_BYTES
    assert tokenizer.tokenize("a" * SUDACHI_MAX_BYTES)
    # SudachiError は型として公開されていないため、メッセージで確かめる
    with pytest.raises(Exception, match="too long"):
        tokenizer.tokenize("a" * (SUDACHI_MAX_BYTES + 1))


def test_tokenizer_can_be_shared_between_threads(tokenizer: SudachiTokenizer) -> None:
    """1つの SudachiTokenizer を複数のスレッドから同時に使っても例外にならない。"""
    text = "吾輩は猫である。名前はまだ無い。" * 100
    errors: list[BaseException] = []

    def run() -> None:
        try:
            for _ in range(10):
                assert "".join(m.surface for m in tokenizer.tokenize(text)) == text
        # スレッドの中の失敗(assert を含む)を集めて、本体で確かめる
        except BaseException as error:
            errors.append(error)

    threads = [threading.Thread(target=run) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []


def test_each_thread_gets_its_own_tokenizer() -> None:
    """SudachiPy の Tokenizer はスレッドごとに作り、同じスレッドでは使い回す。"""
    tokenizer = SudachiTokenizer()
    created: list[object] = []

    def run() -> None:
        created.append(tokenizer._tokenizer())
        assert tokenizer._tokenizer() is created[-1]

    threads = [threading.Thread(target=run) for _ in range(2)]
    for thread in threads:
        thread.start()
        thread.join()

    assert len(created) == 2
    assert created[0] is not created[1]
