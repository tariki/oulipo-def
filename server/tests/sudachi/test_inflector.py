"""活用を合わせた結果を本物のSudachiで解析し直し、語の form が入力文と同じになるかを確かめる。

機能設計書「4. 活用の合わせ」ステップ5: 次の段の語の form は、その文を入力文として解析したときと
同じでなければならない(次の段で置き換え直したときに「ように」「て」などが重ならないため)。
"""

import pytest

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.domain.dictionary import Ending
from deflit.domain.token import Form, Token, WordInfo, WordPos
from deflit.services.ending_classifier import classify_ending
from deflit.services.inflector import Inflector
from deflit.services.word_extractor import WordExtractor
from fixtures.lemma_index import MapLemmaIndex

pytestmark = pytest.mark.sudachi

LEXICON: tuple[tuple[str, WordPos], ...] = (
    ("書く", "v"),
    ("読む", "v"),
    ("消える", "v"),
    ("減少", "v"),
    ("美しい", "a"),
    ("穏やか", "a"),
    ("元", "v"),
)


@pytest.fixture(scope="module")
def extractor() -> WordExtractor:
    return WordExtractor(SudachiTokenizer(), MapLemmaIndex(LEXICON))


def _ending(extractor: WordExtractor, definition: str) -> Ending:
    return classify_ending(extractor.extract(definition)[-1])


def _surface(token: Token) -> str:
    return token.surface + (token.word.copula.surface if token.word and token.word.copula else "")


# (定義文, 元の語の form, 元の語の品詞, 元の文で語の後ろに続く語)。後ろに続く語は、元の文と同じ
# 解析になるよう、「|」の前の元の語と一緒に解析して取り出す(「だ」「ない」だけを解析すると、
# 判定詞・形容詞になるため)
CASES: list[tuple[str, Form, WordPos, str]] = [
    ("手紙を書く", "te_ta", "v", "書い|た。"),
    ("本を読む", "te_ta", "v", "書い|た。"),  # 「た」が「だ」に変わる
    ("火が消える", "te_ta", "v", "読ん|だ。"),  # 「だ」が「た」に変わる
    ("本を読む", "adj_te", "a", "静かで|、"),
    ("火が消える", "adverbial", "a", "早く|育つ"),
    ("急速に減少する", "passive_causative", "v", "食べ|られる"),
    ("本を読む", "passive_causative", "v", "食べ|られる"),
    ("火が消える", "passive_causative", "v", "読ま|れる"),
    ("急速に減少する", "negative", "v", "書か|ない"),
    ("急速に減少する", "negative", "v", "書か|ぬ"),
    ("本を読む", "conditional", "v", "書け|ば"),
    ("火が消える", "volitional", "v", "書こう|。"),
    ("見て美しい", "adj_negative", "a", "早く|ない"),
    ("見て美しい", "te_ta", "a", "早かっ|た"),
    ("見て美しい", "adj_te", "a", "早く|て"),  # 「て」を除く
    ("とても穏やかだ", "attributive", "a", "静かな|人"),
    ("とても穏やかだ", "adverbial", "a", "静かに|育つ"),
    ("とても穏やかだ", "negative", "a", "早く|ない"),
    ("とても穏やかだ", "te_ta", "a", "早かっ|た"),
    # 検証の指摘で足した組
    ("手紙を書く", "adj_negative", "a", "早く|ない"),  # 「ない」を形容詞から助動詞に
    ("見て美しい", "negative", "v", "書か|ない"),  # 「ない」を助動詞から形容詞に
    ("全部が済んだ", "conditional", "v", "書け|ば"),  # 過去の「だ」→「だら」。「ば」を除く
    ("全部が済んだ", "attributive", "v", "書く|人"),
    ("それは猫だ", "attributive", "a", "静かな|人"),  # 名詞の後ろの「だ」→「の」
    ("それは猫だ", "continuative", "a", "早く|、"),
    ("立派なさま", "attributive", "a", "静かな|人"),  # 「だ」を補う
    ("立派なさま", "adverbial", "a", "静かに|育つ"),
    ("立派なさま", "te_ta", "a", "早かっ|た"),
    ("人を怒らせる", "te_ta", "v", "書い|た"),  # 末尾が助動詞
    ("人を怒らせる", "passive_causative", "v", "読ま|れる"),  # せ + られる
    ("こちらへ来る", "te_ta", "v", "読ん|だ"),  # 「来る」(テキスト)。「だ」を「た」に
    ("姿が見えない", "te_ta", "v", "読ん|だ"),  # 「ない」→「なかっ」。「だ」を「た」に
]


def _rest(extractor: WordExtractor, marked: str) -> tuple[Token, ...]:
    head, rest = marked.split("|")
    tokens = extractor.extract(head + rest)
    position = 0
    for index, token in enumerate(tokens):
        if position == len(head):
            return tokens[index:]
        position += len(_surface(token))
    raise AssertionError(marked)


def _offsets(tokens: list[Token] | tuple[Token, ...]) -> dict[int, Token]:
    offsets: dict[int, Token] = {}
    position = 0
    for token in tokens:
        offsets[position] = token
        position += len(_surface(token))
    return offsets


def _shape(token: Token) -> tuple[object, ...]:
    """比べる値。語は表記と form、テキストは表記と morph。"""
    if token.word is not None:
        return (_surface(token), token.word.form)
    return (token.surface, token.morph)


@pytest.mark.parametrize(("definition", "form", "pos", "rest"), CASES)
def test_inflected_text_reanalyzes_to_same_tokens(
    extractor: WordExtractor, definition: str, form: Form, pos: WordPos, rest: str
) -> None:
    # Given: 定義文の body と末尾、元の文で語の後ろにある語(rest の最初の Token)
    tokens = extractor.extract(definition)
    body, ending = tokens[:-1], classify_ending(tokens[-1])
    rest_tokens = _rest(extractor, rest)
    target = WordInfo(pos, 0, form=form, conj="adjective" if pos == "a" else "godan", base="元")

    # When
    result = Inflector().inflect(ending, target, rest_tokens[0], body[-1] if body else None)

    # Then: body + 末尾 + 付け替えた後ろの語 + 残りを入力文として解析し直すと、作った語・足した語・
    # 付け替えた語が、同じ位置に同じ形で現れる
    assert result is not None, (definition, form)
    following = [] if result.drop_next else [result.next_token or rest_tokens[0]]
    produced = [*body, *result.tokens, *following, *rest_tokens[1:]]
    text = "".join(_surface(t) for t in produced)
    again = _offsets(extractor.extract(text))
    checked = [*result.tokens, *following]
    start = sum(len(_surface(t)) for t in body)
    for offset, token in _offsets(checked).items():
        reanalyzed = again.get(start + offset)
        assert reanalyzed is not None, (text, token.surface)
        assert _shape(reanalyzed) == _shape(token), text
