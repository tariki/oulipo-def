# 流用元: oulipo-s-7@b2c3771 server/src/s7/services/sense_service.py
"""見出し語の語義の一覧を作る(SenseService。[P1: F7])。

機能設計書「SenseService」。S+7との違い: 品詞で引き、自動で選べる語義か(auto_selectable)を加える。
定義文は、変換で差し込むのと同じ表示用の定義文(先頭の文)。
"""

from dataclasses import dataclass

from deflit.domain.errors import LemmaNotFoundError
from deflit.domain.token import WordPos
from deflit.repositories.dictionary_repository import DictionaryRepository


@dataclass(frozen=True, slots=True)
class SenseItem:
    """語義の1件。"""

    synset_id: str
    rank: int
    definition: str
    lemmas: tuple[str, ...]
    """その概念の日本語の見出し語(Lemma.id の順)。"""
    auto_selectable: bool
    """自動で選ばれる語義か(定義文に置換先から除外する語を含むなら偽)。"""


@dataclass(frozen=True, slots=True)
class SenseList:
    """見出し語の語義の一覧(rank の順)。"""

    lemma: str
    pos: WordPos
    senses: tuple[SenseItem, ...]


class SenseService:
    """語義の一覧。"""

    def __init__(self, repository: DictionaryRepository) -> None:
        """変換用辞書を受け取る。"""
        self._repository = repository

    def list_senses(self, surface: str, pos: WordPos) -> SenseList:
        """見出し語の語義を、順位の順に、定義文とその概念の見出し語つきで返す。

        Args:
            surface: 見出し語の表記。完全一致で引く(正規化しない。画面は区切りの lemma を渡す)。
            pos: 品詞。

        Returns:
            語義の一覧。

        Raises:
            LemmaNotFoundError: 見出し語が辞書に無いとき。
        """
        lemma = self._repository.find_lemma(surface, pos)
        if lemma is None:
            raise LemmaNotFoundError
        items = tuple(
            SenseItem(
                synset_id=sense.synset_id,
                rank=sense.rank,
                definition=self._repository.synset(sense.synset_id).definition,
                lemmas=tuple(x.surface for x in self._repository.lemmas_of_synset(sense.synset_id)),
                auto_selectable=sense.auto_selectable,
            )
            for sense in self._repository.senses_of(lemma.id)
        )
        return SenseList(lemma=lemma.surface, pos=lemma.pos, senses=items)
