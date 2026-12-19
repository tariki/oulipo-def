# 流用元: oulipo-s-7@b2c3771 server/src/s7/services/noun_extractor.py
"""名詞の候補区間と、辞書との最長一致によるまとめ。

機能設計書「1. 語の抽出」ステップ2の実装(S+7の「名詞抽出と最長一致」から、長文の分割を除いて
切り出したもの)。WordExtractor が使い、辞書ビルダーと共有する。変えたら辞書のバージョンを上げる。
"""

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from deflit.domain.dictionary import LemmaIndex
from deflit.domain.text import Morpheme
from deflit.services.formal_nouns import FORMAL_NOUNS

# 1回に連結を試す形態素の数の上限(1区間の計算量を「形態素数 × 8」に抑える)
MAX_MERGE_MORPHEMES: Final = 8


@dataclass(frozen=True, slots=True)
class NounMatch:
    """候補区間から取り出した名詞。

    Attributes:
        morphemes: 名詞を作る形態素(複合名詞なら複数)。
        lemma_id: 引き当てた品詞 n の見出し語の番号。辞書に無ければNone。
    """

    morphemes: tuple[Morpheme, ...]
    lemma_id: int | None

    @property
    def surface(self) -> str:
        """形態素の表記をつなげたもの(入力文のまま)。"""
        return "".join(m.surface for m in self.morphemes)


def is_noun_candidate(m: Morpheme) -> bool:
    """候補区間に入る形態素か(普通名詞・固有名詞・数詞・接頭辞・名詞的接尾辞)。"""
    return (
        _is_common_noun_or_suffix(m)
        or m.pos[:2] in {("名詞", "固有名詞"), ("名詞", "数詞")}
        or m.pos1 == "接頭辞"
    )


def is_sahen_noun(m: Morpheme) -> bool:
    """サ変可能の普通名詞か(直後が「する」ならサ変動詞の候補にする)。"""
    return m.pos[:3] == ("名詞", "普通名詞", "サ変可能")


def merge_longest(run: Sequence[Morpheme], index: LemmaIndex) -> list[NounMatch | Morpheme]:
    """候補区間を、辞書との最長一致で名詞にまとめる。

    Args:
        run: 候補区間(is_noun_candidate の形態素が連続する範囲)。
        index: 見出し語の引き当て。

    Returns:
        名詞と、名詞にならなかった形態素の列(元の順)。1形態素の普通名詞は辞書に無くても名詞にする。
    """
    result: list[NounMatch | Morpheme] = []
    i = 0
    while i < len(run):
        matched = _match_compound(run, i, index)
        if matched is None and _is_single_noun(run[i]):
            matched = NounMatch(morphemes=(run[i],), lemma_id=lookup_noun(run[i : i + 1], index))
        if matched is None:
            result.append(run[i])
            i += 1
        else:
            result.append(matched)
            i += len(matched.morphemes)
    return result


def lookup_noun(part: Sequence[Morpheme], index: LemmaIndex) -> int | None:
    """形態素の並びから品詞 n の見出し語を引き当てる。

    表記 → 表記のNFKC → Sudachiの正規化表記(1形態素のときだけ)の順に探す。
    """
    surface = "".join(m.surface for m in part)
    candidates = [surface, unicodedata.normalize("NFKC", surface)]
    if len(part) == 1:
        candidates.append(part[0].normalized_form)
    for candidate in dict.fromkeys(candidates):
        lemma_id = index.find_lemma_id(candidate, "n")
        if lemma_id is not None:
            return lemma_id
    return None


def _match_compound(run: Sequence[Morpheme], start: int, index: LemmaIndex) -> NounMatch | None:
    """位置 start から始まる2形態素以上の連結のうち、辞書にある最長のもの。"""
    for end in range(min(len(run), start + MAX_MERGE_MORPHEMES), start + 1, -1):
        part = run[start:end]
        if not any(_is_common_noun_or_suffix(m) for m in part):
            continue
        lemma_id = lookup_noun(part, index)
        if lemma_id is not None:
            return NounMatch(morphemes=tuple(part), lemma_id=lemma_id)
    return None


def _is_common_noun(m: Morpheme) -> bool:
    return m.pos[:2] == ("名詞", "普通名詞")


def _is_common_noun_or_suffix(m: Morpheme) -> bool:
    return _is_common_noun(m) or m.pos[:2] == ("接尾辞", "名詞的")


def _is_single_noun(m: Morpheme) -> bool:
    """1形態素で名詞になるか(普通名詞で、形式名詞でない)。形式名詞は表記だけで判定する。"""
    return _is_common_noun(m) and m.surface not in FORMAL_NOUNS
