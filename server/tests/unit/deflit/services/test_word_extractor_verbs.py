"""複合動詞の形態素の数の上限(機能設計書「1. 語の抽出」ステップ3)。

本物のSudachiでは5つ以上の動詞が続く文を作りにくいため、品詞を固定した形態素で確かめる。
"""

from deflit.domain.text import Morpheme
from deflit.services.word_extractor import MAX_COMPOUND_VERB_MORPHEMES, WordExtractor
from fixtures.fake_tokenizer import FakeTokenizer
from fixtures.lemma_index import MapLemmaIndex

_RENYO = ("動詞", "一般", "*", "*", "五段-ラ行", "連用形-一般")
_TERMINAL = ("動詞", "非自立可能", "*", "*", "五段-ラ行", "終止形-一般")


def _verbs(count: int) -> list[Morpheme]:
    """「あり」「いり」…と連用形が続き、最後が終止形の動詞の並び。"""
    stems = "あいうえおかきくけこ"[:count]
    morphemes = [Morpheme(c + "り", c + "る", c + "る", _RENYO, False) for c in stems[:-1]]
    last = stems[-1]
    return [*morphemes, Morpheme(last + "る", last + "る", last + "る", _TERMINAL, False)]


def test_compound_verb_tries_at_most_four_morphemes() -> None:
    # Given: 5形態素の連結と4形態素の連結が辞書にある
    morphemes = _verbs(5)
    text = "".join(m.surface for m in morphemes)
    index = MapLemmaIndex([("ありいりうりえりおる", "v"), ("ありいりうりえる", "v")])

    # When
    tokens = WordExtractor(FakeTokenizer({text: morphemes}), index).extract(text)

    # Then: 5形態素は試さず、4形態素でまとめる。残りの「おる」は非自立可能なのでテキスト
    assert MAX_COMPOUND_VERB_MORPHEMES == 4
    assert [(t.surface, t.is_word) for t in tokens] == [("ありいりうりえり", True), ("おる", False)]
