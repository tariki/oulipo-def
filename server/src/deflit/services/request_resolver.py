"""見出し語の指定を、辞書の見出し語の番号に直す(RequestResolver。[P1] F6・F7)。

機能設計書「8. 除外と語義の指定の検証」。形式の誤り(400)は API の入力検証が断る。ここでは内容が
辞書に合わない指定を、変換全体を失敗させずに使わないものとして振り分ける(S+7と同じ考え方)。
"""

from collections.abc import Sequence
from dataclasses import dataclass

from deflit.domain.token import WordPos
from deflit.repositories.dictionary_repository import DictionaryRepository


@dataclass(frozen=True, slots=True)
class LemmaRef:
    """見出し語の指定(表記と品詞)。"""

    surface: str
    pos: WordPos


@dataclass(frozen=True, slots=True)
class ResolvedExclusions:
    """置き換えない指定(F6)を直した結果。"""

    lemma_ids: frozenset[int]
    """置き換えない見出し語の番号。"""
    ignored: tuple[LemmaRef, ...]
    """辞書に無いため使わなかった指定(指定の順。重複は1つ)。"""


class RequestResolver:
    """リクエストの見出し語の指定を、変換で使う形に直す。"""

    def __init__(self, repository: DictionaryRepository) -> None:
        """変換用辞書を受け取る。"""
        self._repository = repository

    def resolve_excluded(self, refs: Sequence[LemmaRef]) -> ResolvedExclusions:
        """置き換えない見出し語の指定を、見出し語の番号に直す。

        Args:
            refs: 置き換えない見出し語(表記と品詞)。同じ見出し語の重複は1つとして扱う。

        Returns:
            見出し語の番号と、辞書に無いため使わなかった指定。
        """
        lemma_ids: set[int] = set()
        ignored: list[LemmaRef] = []
        for ref in dict.fromkeys(refs):
            lemma_id = self._repository.find_lemma_id(ref.surface, ref.pos)
            if lemma_id is None:
                ignored.append(ref)
            else:
                lemma_ids.add(lemma_id)
        return ResolvedExclusions(frozenset(lemma_ids), tuple(ignored))
