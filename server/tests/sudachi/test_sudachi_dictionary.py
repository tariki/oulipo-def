"""本物のSudachiが、活用の規則が前提にする名前を返すことを確かめる。

活用の規則はSudachiの活用型・活用形の名前に依存する(docs/architecture.md「リスクと技術的負債」)。
SudachiPy・SudachiDict-core を上げるときは、このテストを必ず通す。
今は一段動詞だけを見る。五段・サ変・カ変・形容詞・助動詞の名前のテストは、
活用の規則(sudachi_names.py など)を作る作業で足す。
"""

import pytest
from sudachipy import Dictionary, SplitMode

pytestmark = pytest.mark.sudachi


def test_sudachi_returns_conjugation_names_for_ichidan_verb() -> None:
    # Given: SudachiDict-core とモードA(docs/architecture.md「形態素解析」)
    tokenizer = Dictionary(dict="core").tokenizer(mode=SplitMode.A)

    # When
    morphemes = tokenizer.tokenize("消えた")

    # Then: 「消え」は下一段の連用形、「た」は助動詞
    first, second = morphemes[0], morphemes[1]
    pos, *_subpos, conj_type, conj_form = first.part_of_speech()
    assert first.surface() == "消え"
    assert first.dictionary_form() == "消える"
    assert pos == "動詞"
    assert (conj_type, conj_form) == ("下一段-ア行", "連用形-一般")
    assert second.surface() == "た"
    assert second.part_of_speech()[0] == "助動詞"
