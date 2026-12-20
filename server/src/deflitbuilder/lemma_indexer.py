"""見出し語に番号を振る(LemmaIndexer)。

機能設計書「Lemma」と「DictionaryBuilder」の LemmaIndexer。ビルド中の LemmaIndex を実装し、
定義文の解析(WordExtractor)が見出し語を引くのに使う。
"""

from collections.abc import Iterable, Mapping, Sequence

from deflit.domain.dictionary import Lemma
from deflit.domain.token import WordPos


class LemmaIndexer:
    """見出し語の一覧。(pos, surface) のコードポイント順に0から番号を振る。"""

    def __init__(self, keys: Iterable[tuple[WordPos, str]]) -> None:
        """見出し語の (品詞, 表記) から番号を振る。

        Args:
            keys: 見出し語の (品詞, 表記)。重なりは1つにまとめる。
        """
        # Pythonの文字列の比較はコードポイント順(タプルは品詞、表記の順に比べる)
        self._lemmas = tuple(
            Lemma(id=index, surface=surface, pos=pos)
            for index, (pos, surface) in enumerate(sorted(set(keys)))
        )
        self._ids = {(lemma.surface, lemma.pos): lemma.id for lemma in self._lemmas}

    @property
    def lemmas(self) -> tuple[Lemma, ...]:
        """見出し語(id の順)。"""
        return self._lemmas

    def find_lemma_id(self, surface: str, pos: WordPos) -> int | None:
        """見出し語の番号を返す(LemmaIndex)。辞書に無ければNone。"""
        return self._ids.get((surface, pos))

    def representative_lemmas(
        self, lemma_synsets: Mapping[tuple[WordPos, str], Sequence[str]]
    ) -> dict[str, str]:
        """概念ごとの代表的な見出し語(Synset.representative_lemma)を決める。

        Args:
            lemma_synsets: (品詞, 表記) → その見出し語の語義の概念ID。

        Returns:
            概念ID → その概念の見出し語のうち、id が最小の語の表記(概念IDの順)。
        """
        smallest: dict[str, Lemma] = {}
        for lemma in self._lemmas:  # id の順に見るため、最初に見た語が最小
            for synset_id in lemma_synsets.get((lemma.pos, lemma.surface), ()):
                smallest.setdefault(synset_id, lemma)
        return {synset_id: smallest[synset_id].surface for synset_id in sorted(smallest)}
