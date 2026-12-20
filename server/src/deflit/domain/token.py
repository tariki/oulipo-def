"""解析済みの語の1単位(Token)と、その情報の型。

機能設計書「データモデル定義」の「値の型: Token」と「4. 活用の合わせ」ステップ1の Form。
定義文の解析結果(辞書ビルダー)と、実行時の段の中身の両方で使う。
"""

from dataclasses import dataclass
from typing import Literal, Self

from deflit.domain.text import Morpheme

# 名詞・動詞・形容詞(日本語WordNetの品詞記号)
WordPos = Literal["n", "v", "a"]

# 元の語の活用形(機能設計書「4. 活用の合わせ」ステップ1の表)
Form = Literal[
    "terminal",
    "attributive",
    "continuative",
    "te_ta",
    "negative",
    "passive_causative",
    "conditional",
    "volitional",
    "adverbial",
    "adj_te",
    "adj_negative",
    "unsupported",
]

# 動詞・形容詞の活用の種類(五段・一段(上一段・下一段)・サ変・カ変・形容詞・形状詞 + 「だ」)
ConjClass = Literal["godan", "ichidan", "sahen", "kahen", "adjective", "adjectival_noun"]


@dataclass(frozen=True, slots=True)
class MorphInfo:
    """後ろの語の活用を決めるための品詞の情報(Sudachiの名前のまま)。

    Attributes:
        pos1: 品詞の大分類(例: 「助動詞」「助詞」「名詞」)。
        dictionary_form: 辞書形(例: 「た」「れる」)。濁った「だ」(「読んだ」)の辞書形は「だ」で、
            判定詞の「だ」と同じになるため、両者は conj_type で区別する。
        conj_type: 活用型(例: 「助動詞-タ」「助動詞-ダ」「下一段-サ行」)。活用しない語は「*」。
    """

    pos1: str
    dictionary_form: str
    conj_type: str

    @classmethod
    def of(cls, morpheme: Morpheme) -> Self:
        """形態素から作る。"""
        return cls(morpheme.pos1, morpheme.dictionary_form, morpheme.conj_type)


@dataclass(frozen=True, slots=True)
class WordInfo:
    """置換対象の語の候補の情報。

    Attributes:
        pos: 名詞・動詞・形容詞のどれとして扱うか。
        lemma_id: 引き当てた見出し語の番号。辞書に無ければNone。
        form: 動詞・形容詞の活用形。名詞はNone。
        conj: 動詞・形容詞の活用の種類。名詞はNone。
        base: 活用の基になる辞書形(例: 「消える」)。名詞はNone。
        copula: 形状詞のときだけ、後ろの「だ」「な」「に」などの助動詞。定義文の末尾に補った
            「だ」も、末尾が形状詞ならここに持つ。
    """

    pos: WordPos
    lemma_id: int | None
    form: Form | None = None
    conj: ConjClass | None = None
    base: str | None = None
    copula: "Token | None" = None


@dataclass(frozen=True, slots=True)
class Token:
    """解析済みの語の1単位。置換対象の語(word がある)か、それ以外の形態素1つ。

    Attributes:
        surface: 文章中の表記(活用した形)。
        word: 置換対象の語の候補ならその情報。テキストならNone。
        morph: 後ろの語の活用を決めるための品詞の情報。
    """

    surface: str
    word: WordInfo | None
    morph: MorphInfo

    @property
    def is_word(self) -> bool:
        """置換対象の語の候補か。"""
        return self.word is not None

    @property
    def display_surface(self) -> str:
        """文章中の表記。形状詞の語は、後ろの「だ」の系列(copula)の表記もつなげる。"""
        copula = self.word.copula if self.word is not None else None
        return self.surface if copula is None else self.surface + copula.surface
