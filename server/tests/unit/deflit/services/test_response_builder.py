"""レスポンスの区切りの組み立て(response_builder)のテスト。Token は手で作る。"""

from deflit.domain.token import MorphInfo, Token, WordInfo
from deflit.domain.transform import StageToken, StageTokens, TransformResult, WordOutcome
from deflit.services.response_builder import (
    StageCounts,
    TextSegment,
    WordSegment,
    build_stages,
    count_first_stage,
)

TEXT = MorphInfo("助詞", "が", "*")
CAT = Token("猫", WordInfo("n", 0), MorphInfo("名詞", "猫", "*"))
BIRD = Token("鳥", WordInfo("n", None), MorphInfo("名詞", "鳥", "*"))
RUN = Token(
    "走っ",
    WordInfo("v", 1, form="te_ta", conj="godan", base="走る"),
    MorphInfo("動詞", "走る", "五段-ラ行"),
)
QUIET = Token(
    "静か",
    WordInfo(
        "a",
        2,
        form="attributive",
        conj="adjectival_noun",
        base="静か",
        copula=Token("な", None, MorphInfo("助動詞", "だ", "助動詞-ダ")),
    ),
    MorphInfo("形状詞", "静か", "*"),
)
LEMMAS = {0: "猫", 1: "走る", 2: "静か"}
REPLACED = WordOutcome("replaced", "91000001-n", "ネコ")
UNEXPANDED = WordOutcome("unexpanded", None, None)


def _text(surface: str, origin: int | None = None) -> StageToken:
    return StageToken(Token(surface, None, TEXT), origin, None)


def _stage(depth: int, tokens: list[StageToken]) -> StageTokens:
    return StageTokens(depth, tuple(tokens), 0)


def test_merges_consecutive_text_with_same_origin() -> None:
    # Given: 深さ1。「ネコ科の」は語0の定義文、「、」は前の段から引き継いだテキスト
    stage = _stage(
        1, [_text("ネコ", 0), _text("科", 0), _text("の", 0), _text("、", None), _text("!", None)]
    )
    result = TransformResult((_stage(0, []), stage), ((), ()), None, 0)

    (_, view) = build_stages(result, LEMMAS.__getitem__)

    assert view.segments == (TextSegment("ネコ科の", 0), TextSegment("、!", None))
    assert (view.text, view.char_count) == ("ネコ科の、!", 6)


def test_word_segments() -> None:
    stage = _stage(
        0,
        [
            StageToken(CAT, None, None),
            _text("が"),
            StageToken(QUIET, None, None),
            StageToken(BIRD, None, None),
            StageToken(RUN, None, None),
        ],
    )
    outcomes = (REPLACED, UNEXPANDED, WordOutcome("not_in_dictionary", None, None), UNEXPANDED)
    result = TransformResult((stage,), (outcomes,), None, 0)

    (view,) = build_stages(result, LEMMAS.__getitem__)

    assert view.text == "猫が静かな鳥走っ"
    assert view.segments == (
        WordSegment(0, "猫", "n", "猫", "replaced", "91000001-n", "ネコ", None, None),
        TextSegment("が", None),
        WordSegment(1, "静かな", "a", "静か", "unexpanded", None, None, None, None),
        WordSegment(2, "鳥", "n", None, "not_in_dictionary", None, None, None, None),
        WordSegment(3, "走っ", "v", "走る", "unexpanded", None, None, None, None),
    )


def test_carried_word_keeps_carried_from() -> None:
    stage = _stage(1, [StageToken(BIRD, None, 3)])
    result = TransformResult((_stage(0, []), stage), ((), (UNEXPANDED,)), None, 0)

    (_, view) = build_stages(result, LEMMAS.__getitem__)

    (segment,) = view.segments
    assert isinstance(segment, WordSegment)
    assert (segment.origin, segment.carried_from) == (None, 3)


def test_count_first_stage() -> None:
    stage0 = _stage(
        0,
        [
            StageToken(CAT, None, None),
            StageToken(RUN, None, None),
            StageToken(QUIET, None, None),
            StageToken(BIRD, None, None),
            StageToken(RUN, None, None),
        ],
    )
    outcomes0 = (
        REPLACED,  # 名詞は inflectable に数えない
        WordOutcome("cannot_inflect", None, None),
        REPLACED,
        WordOutcome("not_in_dictionary", None, None),
        WordOutcome("excluded", None, None),
    )
    result = TransformResult((stage0, _stage(1, [])), (outcomes0, ()), None, 0)

    assert count_first_stage(result) == StageCounts(
        word_count=5,
        excluded_count=1,
        replaced_count=2,
        cannot_inflect_count=1,
        inflectable_count=2,
    )


def test_count_first_stage_is_zero_when_depth_one_was_not_made() -> None:
    stage0 = _stage(0, [StageToken(CAT, None, None)])
    result = TransformResult((stage0,), ((UNEXPANDED,),), None, 0)
    assert count_first_stage(result) == StageCounts(0, 0, 0, 0, 0)


def test_adjacent_text_with_different_origins_is_split() -> None:
    # 語0の定義文の直後に語1の定義文が来ても、別の区切りにする(定義文のまとまりを保つ)
    stage = _stage(1, [_text("ネコ科の", 0), _text("動物", 0), _text("人を", 1), _text("、", None)])
    result = TransformResult((_stage(0, []), stage), ((), ()), None, 0)

    (_, view) = build_stages(result, LEMMAS.__getitem__)

    assert view.segments == (
        TextSegment("ネコ科の動物", 0),
        TextSegment("人を", 1),
        TextSegment("、", None),
    )
