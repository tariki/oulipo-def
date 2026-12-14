from typing import get_args

import pytest

from deflit.domain.token import MorphInfo, Token
from deflit.domain.transform import (
    StageToken,
    StageTokens,
    TransformResult,
    Truncation,
    TruncationReason,
    WordOutcome,
    WordStatus,
)


def test_word_status_values_match_api() -> None:
    # 機能設計書「変換リクエストとレスポンス」の WordStatus(APIと同じ綴り)
    assert get_args(WordStatus) == (
        "replaced",
        "not_in_dictionary",
        "cannot_inflect",
        "no_usable_sense",
        "excluded",
        "unexpanded",
    )


def test_truncation_reason_values_match_api() -> None:
    assert get_args(TruncationReason) == ("stage_too_long",)


def test_stage_token_requires_correspondence_fields() -> None:
    # 段の展開で付け忘れないよう、origin と carried_from は既定値を持たない
    token = Token("猫", None, MorphInfo("名詞", "猫", "*"))
    with pytest.raises(TypeError):
        StageToken(token)  # type: ignore[call-arg]
    assert StageToken(token, origin=0, carried_from=None).origin == 0


def test_transform_result_holds_stages_outcomes_and_truncation() -> None:
    # Given: 深さ0だけを作り、深さ1で打ち切った結果
    stage0 = StageTokens(depth=0, tokens=(), char_count=0)

    # When
    result = TransformResult(
        stages=(stage0,),
        outcomes=((WordOutcome(status="unexpanded", synset_id=None, representative_lemma=None),),),
        truncation=Truncation(depth=1, reason="stage_too_long"),
        generated_chars=100_001,
    )

    # Then
    assert result.truncation is not None
    assert result.truncation.depth == 1
    assert result.outcomes[0][0].synset_id is None
