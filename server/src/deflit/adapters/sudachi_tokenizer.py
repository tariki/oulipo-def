# 流用元: oulipo-s-7@b2c3771 server/src/s7/adapters/sudachi_tokenizer.py
"""Sudachi(SudachiDict-core)による Tokenizer の実装。

取り込んでよいのは app.py・composition.py と辞書ビルダーだけ
(docs/repository-structure.md「依存関係のルール」の契約 #2)。
"""

import threading

from sudachipy import Dictionary, SplitMode
from sudachipy import Tokenizer as SudachiCoreTokenizer

from deflit.domain.text import Morpheme


class SudachiTokenizer:
    """Sudachiのモード A で文章を区切る。複数のスレッドから同時に使ってよい。

    辞書は生成時に1回だけ読み込み、すべてのスレッドで共有する。SudachiPy の Tokenizer は
    同時に使うと SudachiError(Tokenizer is already in use)になるため、Tokenizer は
    スレッドごとに作る(S+7 が 2026-10-31 に SudachiPy 0.7.0 で確認)。
    """

    def __init__(self) -> None:
        """SudachiDict-core を読み込む。"""
        self._dictionary = Dictionary(dict="core")
        self._local = threading.local()

    def tokenize(self, text: str) -> list[Morpheme]:
        """文章を区切る。

        Args:
            text: 区切る文章(入力文か定義文)。

        Returns:
            形態素の列。表記をつなげると text に戻る。
        """
        return [
            Morpheme(
                surface=m.surface(),
                dictionary_form=m.dictionary_form(),
                normalized_form=m.normalized_form(),
                pos=tuple(m.part_of_speech()),
                is_oov=m.is_oov(),
            )
            for m in self._tokenizer().tokenize(text)
        ]

    def _tokenizer(self) -> SudachiCoreTokenizer:
        """このスレッドの Tokenizer(初めて使うときに作る)。"""
        tokenizer: SudachiCoreTokenizer | None = getattr(self._local, "tokenizer", None)
        if tokenizer is None:
            tokenizer = self._dictionary.tokenizer(mode=SplitMode.A)
            self._local.tokenizer = tokenizer
        return tokenizer
