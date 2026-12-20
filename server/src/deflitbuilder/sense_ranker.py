# 流用元: oulipo-s-7@b2c3771 server/src/s7builder/sense_ranker.py
"""見出し語の語義に順位を付ける(SenseRanker)。

機能設計書「Sense」と「2. 語義の選択」の材料。順位の付け方はS+7と同じ。
"""

from collections.abc import Mapping, Sequence, Set

from deflit.domain.dictionary import Sense


def rank_senses(
    lemma_id: int,
    synset_ids: Sequence[str],
    scores: Mapping[str, int],
    unselectable: Set[str],
) -> list[Sense]:
    """1つの見出し語の語義を、スコアの大きい順(同じなら概念IDの順)に並べる。

    Args:
        lemma_id: 見出し語の番号。
        synset_ids: その見出し語の語義の概念ID。
        scores: 概念ID → スコア(英語の語義頻度の合計)。無い概念は0。
        unselectable: 自動では選ばない概念ID(順位には影響しない)。

    Returns:
        順位(rank)を付けた語義。rank の順。
    """
    ordered = sorted(synset_ids, key=lambda synset_id: (-scores.get(synset_id, 0), synset_id))
    return [
        Sense(
            lemma_id=lemma_id,
            synset_id=synset_id,
            score=scores.get(synset_id, 0),
            rank=rank,
            auto_selectable=synset_id not in unselectable,
        )
        for rank, synset_id in enumerate(ordered)
    ]
