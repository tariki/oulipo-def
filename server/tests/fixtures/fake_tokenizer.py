# 流用元: oulipo-s-7@b2c3771 server/tests/fixtures/fake_tokenizer.py
"""決まった形態素を返す Tokenizer。本物のSudachiに左右されず、期待値を固定するため。

品詞は本物のSudachiの名前に合わせる(tests/sudachi/ のテストで確かめた名前)。活用の名前に
依存するテストは、本物のSudachi(tests/sudachi/)で行う。
"""

from collections.abc import Mapping, Sequence
from typing import Final, Literal

from deflit.domain.text import Morpheme

# 形態素の種類 → Sudachiの品詞(6要素)
MorphemeKind = Literal[
    "noun",
    "sahen_noun",
    "proper",
    "numeral",
    "prefix",
    "suffix",
    "pronoun",
    "particle",
    "verb",
    "symbol",
    "space",
]
_POS: Final[Mapping[MorphemeKind, tuple[str, ...]]] = {
    "noun": ("名詞", "普通名詞", "一般", "*", "*", "*"),
    "sahen_noun": ("名詞", "普通名詞", "サ変可能", "*", "*", "*"),
    "proper": ("名詞", "固有名詞", "地名", "一般", "*", "*"),
    "numeral": ("名詞", "数詞", "*", "*", "*", "*"),
    "prefix": ("接頭辞", "*", "*", "*", "*", "*"),
    "suffix": ("接尾辞", "名詞的", "一般", "*", "*", "*"),
    "pronoun": ("代名詞", "*", "*", "*", "*", "*"),
    "particle": ("助詞", "格助詞", "*", "*", "*", "*"),
    "verb": ("動詞", "一般", "*", "*", "五段-カ行", "終止形-一般"),
    "symbol": ("補助記号", "句点", "*", "*", "*", "*"),
    "space": ("空白", "*", "*", "*", "*", "*"),
}


def morpheme(
    surface: str,
    kind: MorphemeKind = "noun",
    normalized_form: str | None = None,
    dictionary_form: str | None = None,
) -> Morpheme:
    """テスト用の形態素を作る。辞書形と正規化表記は、指定が無ければ表記と同じにする。"""
    return Morpheme(
        surface,
        dictionary_form or surface,
        normalized_form or surface,
        _POS[kind],
        is_oov=False,
    )


class FakeTokenizer:
    """対応表から形態素を返す。対応表に無い文章は1つの未知語にする。"""

    def __init__(self, sentences: Mapping[str, Sequence[Morpheme]]) -> None:
        self._sentences = sentences

    def tokenize(self, text: str) -> list[Morpheme]:
        if text in self._sentences:
            return list(self._sentences[text])
        return [Morpheme(text, text, text, _POS["noun"], is_oov=True)]
