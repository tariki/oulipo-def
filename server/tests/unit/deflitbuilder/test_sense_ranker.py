# 流用元: oulipo-s-7@b2c3771 server/tests/unit/s7builder/test_sense_ranker.py
from deflit.domain.dictionary import Sense
from deflitbuilder.sense_ranker import rank_senses


def test_rank_senses_orders_by_score_then_synset_id() -> None:
    # Given: 99000003 と 99000001 が同点、99000002 はスコアが無い(0)
    scores = {"99000001-n": 5, "99000003-n": 5, "99000004-n": 9}

    # When
    senses = rank_senses(
        7, ["99000003-n", "99000002-n", "99000001-n", "99000004-n"], scores, frozenset()
    )

    # Then
    assert senses == [
        Sense(lemma_id=7, synset_id="99000004-n", score=9, rank=0, auto_selectable=True),
        Sense(lemma_id=7, synset_id="99000001-n", score=5, rank=1, auto_selectable=True),
        Sense(lemma_id=7, synset_id="99000003-n", score=5, rank=2, auto_selectable=True),
        Sense(lemma_id=7, synset_id="99000002-n", score=0, rank=3, auto_selectable=True),
    ]


def test_unselectable_senses_keep_their_rank() -> None:
    # Given: 最もスコアの大きい語義が、自動では選ばない語義
    scores = {"99000001-v": 9, "99000002-v": 1}

    # When
    senses = rank_senses(3, ["99000002-v", "99000001-v"], scores, frozenset({"99000001-v"}))

    # Then: 順位は変わらず、auto_selectable だけが偽になる
    assert [(s.synset_id, s.rank, s.auto_selectable) for s in senses] == [
        ("99000001-v", 0, False),
        ("99000002-v", 1, True),
    ]
