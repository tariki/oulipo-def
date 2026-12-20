from collections.abc import Mapping

from deflit.domain.dictionary import Lemma
from deflit.domain.token import WordPos
from deflitbuilder.lemma_indexer import LemmaIndexer


def test_numbers_lemmas_in_code_point_order_of_pos_then_surface() -> None:
    # Given: 品詞の記号は a < n < v。かな(U+30xx)は漢字(U+4Exx〜)より先
    indexer = LemmaIndexer(
        [("n", "猫"), ("v", "走る"), ("n", "ネコ"), ("a", "美しい"), ("n", "猫")]
    )

    # Then: 重なりは1つにまとめる
    assert indexer.lemmas == (
        Lemma(0, "美しい", "a"),
        Lemma(1, "ネコ", "n"),
        Lemma(2, "猫", "n"),
        Lemma(3, "走る", "v"),
    )


def test_find_lemma_id_distinguishes_pos() -> None:
    indexer = LemmaIndexer([("n", "関与"), ("v", "関与")])

    assert indexer.find_lemma_id("関与", "n") == 0
    assert indexer.find_lemma_id("関与", "v") == 1
    assert indexer.find_lemma_id("関与", "a") is None
    assert indexer.find_lemma_id("関与する", "v") is None


def test_representative_lemma_is_surface_with_smallest_id() -> None:
    # Given: 1-n は「猫」と「ネコ」の語義。「ネコ」の id が小さい
    lemma_synsets: Mapping[tuple[WordPos, str], tuple[str, ...]] = {
        ("n", "猫"): ("1-n", "2-n"),
        ("n", "ネコ"): ("1-n",),
        ("v", "走る"): ("9-v",),
    }
    indexer = LemmaIndexer(lemma_synsets)

    # When
    representatives = indexer.representative_lemmas(lemma_synsets)

    # Then
    assert representatives == {"1-n": "ネコ", "2-n": "猫", "9-v": "走る"}
    assert list(representatives) == sorted(representatives)
