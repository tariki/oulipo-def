# 流用元: oulipo-s-7@b2c3771 server/src/s7/domain/text.py
"""形態素解析の結果の型。"""

from dataclasses import dataclass

# Sudachiの品詞(6要素)の位置(機能設計書「Sudachiの名前との対応」)
_POS1 = 0
_CONJ_TYPE = 4
_CONJ_FORM = 5


@dataclass(frozen=True, slots=True)
class Morpheme:
    """形態素。Tokenizer が返す(用語集「形態素(Morpheme)」)。

    Attributes:
        surface: 表記。
        dictionary_form: 辞書形(例: 「読ん」→「読む」)。濁った「だ」(「読んだ」)は「だ」で、判定詞の
            「だ」と同じになる(活用型で区別する)。
        normalized_form: 正規化表記(例: 「子ども」→「子供」)。
        pos: 品詞(Sudachiの品詞体系の6要素。5番目が活用型、6番目が活用形)。
        is_oov: 未知語かどうか。
    """

    surface: str
    dictionary_form: str
    normalized_form: str
    pos: tuple[str, ...]
    is_oov: bool

    @property
    def pos1(self) -> str:
        """品詞の大分類(例: 「名詞」「動詞」「助動詞」)。"""
        return self.pos[_POS1]

    @property
    def conj_type(self) -> str:
        """活用型(例: 「五段-マ行」「助動詞-タ」)。活用しない語は「*」。"""
        return self.pos[_CONJ_TYPE]

    @property
    def conj_form(self) -> str:
        """活用形(例: 「連用形-撥音便」「終止形-一般」)。活用しない語は「*」。"""
        return self.pos[_CONJ_FORM]
