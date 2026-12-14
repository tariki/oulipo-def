# 流用元: oulipo-s-7@b2c3771 server/src/s7/adapters/tokenizer.py
"""形態素解析のインターフェース。テストでは偽物(tests/fixtures/fake_tokenizer.py)に差し替える。"""

from typing import Protocol

from deflit.domain.text import Morpheme


class Tokenizer(Protocol):
    """文章を形態素に区切る(分割モードA。機能設計書「1. 語の抽出」ステップ1)。"""

    def tokenize(self, text: str) -> list[Morpheme]:
        """文章を区切る。

        Args:
            text: 区切る文章。入力文(2,000文字まで)か定義文。どちらもSudachiの入力の上限
                (UTF-8で約49KB)より十分小さいため、分割しない。

        Returns:
            形態素の列。表記をつなげると text に戻る。
        """
        ...
