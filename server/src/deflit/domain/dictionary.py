# 流用元: oulipo-s-7@b2c3771 server/src/s7/domain/dictionary.py
"""変換用辞書のエンティティ。

機能設計書「変換用辞書のエンティティ」の実装。辞書ビルダーが作り、サーバーが読み込む。
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from deflit.domain.token import Token, WordPos

# 定義文の末尾の種類(機能設計書「4. 活用の合わせ」ステップ2)
EndingClass = Literal[
    "godan",
    "ichidan",
    "sahen",
    "kahen",
    "adjective",
    "past",
    "copula",
    "nominal",
    "other",
]


@dataclass(frozen=True, slots=True)
class Lemma:
    """見出し語。表記と品詞の組ごとに1つ(語義が複数あってもまとめる)。

    Attributes:
        id: 見出し語の番号(0始まり)。(pos, surface) のコードポイント順に振る。
        surface: 表記(例: 「図書館」「消える」「美しい」「立派」)。動詞は辞書形。
        pos: 品詞。
    """

    id: int
    surface: str
    pos: WordPos


@dataclass(frozen=True, slots=True)
class Ending:
    """定義文の末尾の語。活用の合わせに使う。

    Attributes:
        token: 末尾の語(辞書形の表記で持つ)。
        ending_class: 末尾の種類。
        godan_row: 五段の行(例: 「カ」「ガ」「ワア」)。ending_class が godan のときだけ。
    """

    token: Token
    ending_class: EndingClass
    godan_row: str | None = None


@dataclass(frozen=True, slots=True)
class Synset:
    """概念。日本語の見出し語を持つ名詞・動詞・形容詞の概念だけを持つ。

    Attributes:
        id: 日本語WordNetの概念ID(例: 「02121620-n」)。末尾は n・v・a。
        pos: 品詞。
        definition: 表示用の定義文(先頭の文。末尾の「。」と括弧書きを除いたもの)。
        body: definition を解析した Token の列のうち、末尾の語(ending)を除いた部分。
        ending: 末尾の語。定義文が空になった概念ならNone。
        representative_lemma: その概念の日本語の見出し語のうち、Lemma.id が最小の語の表記。
    """

    id: str
    pos: WordPos
    definition: str
    body: tuple[Token, ...]
    ending: Ending | None
    representative_lemma: str


@dataclass(frozen=True, slots=True)
class Sense:
    """見出し語の語義(見出し語と概念の組)。

    Attributes:
        lemma_id: 見出し語の番号。
        synset_id: 概念ID。
        score: その概念の英語の語義の freq の合計。頻度が無い概念は0。
        rank: 同じ見出し語の語義の中での順位(0が最もよく使われる語義)。
        auto_selectable: 自動で選んでよい語義か(定義文に置換先から除外する語を含まない)。
    """

    lemma_id: int
    synset_id: str
    score: int
    rank: int
    auto_selectable: bool


@dataclass(frozen=True, slots=True)
class DictionaryMeta:
    """変換用辞書のメタ情報。

    Attributes:
        dictionary_version: 変換用辞書のバージョン(例: 「2026.12.0」)。
        wordnet_version: 元データのバージョン(「wnjpn-1.1」)。
        sudachidict_version: 定義文の解析に使ったSudachiDict(例: 「core-20261015」)。
        built_at: 辞書のバージョンを決めた日(ISO 8601)。ビルドの決定性のため実行時刻は使わない。
        format_version: body・ending のJSONの形式の版(最初は1)。
        lemma_count: 見出し語の数。
        lemma_count_by_pos: 品詞ごとの見出し語の数。
        synset_count: 概念の数。
    """

    dictionary_version: str
    wordnet_version: str
    sudachidict_version: str
    built_at: str
    format_version: int
    lemma_count: int
    lemma_count_by_pos: Mapping[WordPos, int]
    synset_count: int


class LemmaIndex(Protocol):
    """表記と品詞から見出し語の番号を引く(用語集「LemmaIndex」)。

    語の抽出はこれだけを使う。サーバーでは DictionaryRepository、辞書ビルダーではビルド中の
    見出し語の一覧が実装する。
    """

    def find_lemma_id(self, surface: str, pos: WordPos) -> int | None:
        """見出し語の番号を返す。

        Args:
            surface: 表記(動詞は辞書形)。
            pos: 品詞。

        Returns:
            見出し語の番号。辞書に無ければNone。
        """
        ...
