"""定義文を加工し、解析して body と ending に分ける(DefinitionAnalyzer)。

機能設計書「5. 定義文の事前解析」。実行時に定義文を解析しなくて済むように、ビルド時に解析する。
"""

from dataclasses import dataclass
from typing import Final

from deflit.domain.dictionary import Ending
from deflit.domain.token import Token
from deflit.services.ending_classifier import classify_ending
from deflit.services.word_extractor import WordExtractor

# 末尾から除く文字。句点と空白(機能設計書)に加え、読点とコロン(本物で26件。除かないと末尾の語を
# 活用させられない)
_TRAILING: Final = "。、：: \t\n　"
_CLOSERS: Final = "）)"
_OPENERS: Final = "（("


@dataclass(frozen=True, slots=True)
class CleanedDefinition:
    """加工した定義文。

    Attributes:
        text: 表示用の定義文(Synset.definition)。空のことがある。
        parenthetical_removed: 末尾の括弧書きを除いたか。
    """

    text: str
    parenthetical_removed: bool


@dataclass(frozen=True, slots=True)
class AnalyzedDefinition:
    """解析した定義文。

    Attributes:
        definition: 表示用の定義文。
        body: 解析した Token の列のうち、末尾の語を除いた部分。
        ending: 末尾の語。定義文が空ならNone。
        parenthetical_removed: 末尾の括弧書きを除いたか。
    """

    definition: str
    body: tuple[Token, ...]
    ending: Ending | None
    parenthetical_removed: bool


def clean_definition(raw: str) -> CleanedDefinition:
    """末尾の句点・空白などと、末尾の括弧書き(1回だけ)を除く。

    括弧書きは、末尾の閉じ括弧に対応する開き括弧から後ろ(入れ子を含む。全角と半角は区別しない)。
    対応する開き括弧が無ければ除かない。除いた後にも、末尾の句点・空白などを除く
    (「…する。(略)」のような形のため)。

    Args:
        raw: 日本語WordNetの定義文(sid = 0 の文)。

    Returns:
        加工した定義文。
    """
    text = raw.rstrip(_TRAILING)
    start = _parenthetical_start(text)
    if start is None:
        return CleanedDefinition(text=text, parenthetical_removed=False)
    return CleanedDefinition(text=text[:start].rstrip(_TRAILING), parenthetical_removed=True)


def _parenthetical_start(text: str) -> int | None:
    if not text.endswith(tuple(_CLOSERS)):
        return None
    depth = 0
    for index in range(len(text) - 1, -1, -1):
        if text[index] in _CLOSERS:
            depth += 1
        elif text[index] in _OPENERS:
            depth -= 1
            if depth == 0:
                return index
    return None


class DefinitionAnalyzer:
    """定義文を加工して解析する。"""

    def __init__(self, extractor: WordExtractor) -> None:
        """入力文と同じ規則で定義文を解析するため、語の抽出を受け取る。

        Args:
            extractor: ビルド中の見出し語の一覧(LemmaIndexer)で引く WordExtractor。
        """
        self._extractor = extractor

    def analyze(self, raw: str) -> AnalyzedDefinition:
        """定義文を加工し、解析して body と ending に分ける。

        末尾の Token を ending にし、残りを body にする(body と ending をつなげると、ending の
        表記と活用形を辞書形にしたことを除き、加工した定義文を解析した結果に戻る)。語は複数の
        形態素からなる1つの Token のため、末尾の形態素が複合語やサ変動詞の「する」の一部なら、
        語全体が ending になる。末尾が助動詞なら、助動詞だけが
        ending になり、直前の動詞・形容詞は body に語として残る。記号で終わる定義文は、記号が
        ending になる(other。活用を合わせられない)。

        Args:
            raw: 日本語WordNetの定義文。

        Returns:
            解析した定義文。加工して空になったら、body は空、ending はNone(空でない定義文は
            1つ以上の Token になるため、ending がNoneなら定義文は空)。
        """
        cleaned = clean_definition(raw)
        tokens = self._extractor.extract(cleaned.text) if cleaned.text else ()
        if not tokens:
            return AnalyzedDefinition(cleaned.text, (), None, cleaned.parenthetical_removed)
        return AnalyzedDefinition(
            definition=cleaned.text,
            body=tokens[:-1],
            ending=classify_ending(tokens[-1]),
            parenthetical_removed=cleaned.parenthetical_removed,
        )
