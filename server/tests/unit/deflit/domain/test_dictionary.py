from typing import get_args

from deflit.domain.dictionary import Ending, EndingClass, LemmaIndex, Synset
from deflit.domain.token import MorphInfo, Token, WordInfo, WordPos


class _MapIndex:
    """テスト用の LemmaIndex。"""

    def __init__(self, entries: dict[tuple[str, WordPos], int]) -> None:
        self._entries = entries

    def find_lemma_id(self, surface: str, pos: WordPos) -> int | None:
        return self._entries.get((surface, pos))


def _lookup(index: LemmaIndex, surface: str, pos: WordPos) -> int | None:
    return index.find_lemma_id(surface, pos)


def test_ending_class_values_match_functional_design() -> None:
    # 機能設計書「値の型: Ending」の順
    assert get_args(EndingClass) == (
        "godan",
        "ichidan",
        "sahen",
        "kahen",
        "adjective",
        "past",
        "copula",
        "nominal",
        "other",
    )


def test_lemma_index_distinguishes_pos() -> None:
    # Given: 名詞の「関与」と動詞の「関与」は別の見出し語
    index = _MapIndex({("関与", "n"): 3, ("関与", "v"): 4})

    # When / Then: Protocol を満たす実装として使える
    assert _lookup(index, "関与", "n") == 3
    assert _lookup(index, "関与", "v") == 4
    assert _lookup(index, "関与", "a") is None


def test_synset_body_and_ending_hold_tokens() -> None:
    # Given: 「消える」で終わる定義文
    ending_token = Token(
        "消える",
        WordInfo(pos="v", lemma_id=4321, conj="ichidan", base="消える"),
        MorphInfo("動詞", "消える", "下一段-ア行"),
    )
    body = (Token("見え", None, MorphInfo("動詞", "見える", "下一段-ア行")),)

    # When
    synset = Synset(
        id="00360932-v",
        pos="v",
        definition="見えなくなって消える",
        body=body,
        ending=Ending(token=ending_token, ending_class="ichidan"),
        representative_lemma="消える",
    )

    # Then
    assert synset.ending is not None
    assert synset.ending.godan_row is None
    assert synset.body[0].surface == "見え"
