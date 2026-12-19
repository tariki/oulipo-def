"""テスト用の LemmaIndex。表記と品詞の組に、一覧の順で番号を振る。"""

from collections.abc import Iterable

from deflit.domain.token import WordPos


class MapLemmaIndex:
    """(表記, 品詞) → 見出し語の番号。

    番号は渡した順(0始まり)。本物の辞書の番号の振り方(コードポイント順)とは違うため、
    テストでは番号ではなく surface_of で表記に戻して確かめる。
    """

    def __init__(self, entries: Iterable[tuple[str, WordPos]]) -> None:
        self._ids: dict[tuple[str, WordPos], int] = {}
        for entry in entries:
            self._ids.setdefault(entry, len(self._ids))
        self._surfaces = {lemma_id: surface for (surface, _pos), lemma_id in self._ids.items()}

    @classmethod
    def nouns(cls, surfaces: Iterable[str]) -> "MapLemmaIndex":
        """名詞だけの辞書。"""
        return cls((surface, "n") for surface in surfaces)

    def find_lemma_id(self, surface: str, pos: WordPos) -> int | None:
        return self._ids.get((surface, pos))

    def surface_of(self, lemma_id: int | None) -> str | None:
        """番号から表記に戻す。Noneならそのまま。"""
        return None if lemma_id is None else self._surfaces[lemma_id]
