"""見出し語・語義の指定を、辞書の見出し語の番号に直す(RequestResolver。[P1] F6・F7)。

機能設計書「8. 除外と語義の指定の検証」。形式の誤り(400)は API の入力検証が断る。ここでは内容が
辞書に合わない指定を、変換全体を失敗させずに使わないものとして振り分ける(S+7と同じ考え方)。
"""

from collections.abc import Mapping, Sequence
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


@dataclass(frozen=True, slots=True)
class SenseRef:
    """語義の指定(見出し語の表記と品詞、使う概念)。"""

    surface: str
    pos: WordPos
    synset_id: str


@dataclass(frozen=True, slots=True)
class ResolvedOverrides:
    """語義の指定(F7)を直した結果。"""

    by_lemma_id: Mapping[int, str]
    """見出し語の番号 → 使う概念ID。"""
    ignored: tuple[SenseRef, ...]
    """辞書に無い見出し語、またはその見出し語の語義でない概念のため使わなかった指定(指定の順)。"""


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

    def resolve_overrides(
        self, refs: Sequence[SenseRef], excluded: frozenset[int] = frozenset()
    ) -> ResolvedOverrides:
        """語義の指定を、見出し語の番号と概念IDの組に直す。

        Args:
            refs: 語義の指定。同じ見出し語への指定が重なれば、配列で後のものを使う。
            excluded: 置き換えない見出し語の番号。除外が優先され、その見出し語への指定は使わず、
                使わなかった指定にも入れない(機能設計書「8. 除外と語義の指定の検証」)。

        Returns:
            見出し語の番号 → 概念ID と、使わなかった指定。
        """
        by_lemma_id: dict[int, str] = {}
        ignored: list[SenseRef] = []
        for ref in refs:
            lemma_id = self._repository.find_lemma_id(ref.surface, ref.pos)
            if lemma_id is not None and lemma_id in excluded:
                continue
            senses = () if lemma_id is None else self._repository.senses_of(lemma_id)
            if lemma_id is None or all(sense.synset_id != ref.synset_id for sense in senses):
                if ref not in ignored:
                    ignored.append(ref)
                continue
            by_lemma_id[lemma_id] = ref.synset_id
        return ResolvedOverrides(by_lemma_id, tuple(ignored))
