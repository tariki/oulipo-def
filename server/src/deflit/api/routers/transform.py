# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/routers/transform.py
"""POST /api/v1/transform(TransformRouter)。

機能設計書「TransformRouter」。S+7との違い: 段(stages)と区切り(segments)を返す。変換の後に、
生成した文字数を利用制限に記録する(機能設計書「RateLimiter」)。
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from deflit.api.dependencies import Services, check_generated_chars, get_services, rate_limit_key
from deflit.api.middleware.rate_limiter import RateLimiter
from deflit.api.schemas.errors import ErrorResponse
from deflit.api.schemas.transform import (
    LemmaKey,
    SenseOverride,
    Stage,
    StageCounts,
    TextSegment,
    TransformMeta,
    TransformRequest,
    TransformResponse,
    Truncation,
    WordSegment,
)
from deflit.domain import limits
from deflit.services import response_builder
from deflit.services.request_resolver import LemmaRef, SenseRef

router = APIRouter()

_ERRORS = {
    status: {"model": ErrorResponse, "description": description}
    for status, description in [
        (400, "入力の不備"),
        (413, "本文が1MBを超える"),
        (429, "利用制限を超えた、または混み合っている(Retry-After の秒数後に再試行する)"),
        (500, "想定外のエラー"),
        (503, "起動中(Retry-After の秒数後に再試行する)"),
    ]
}


@router.post(
    "/api/v1/transform",
    response_model=TransformResponse,
    response_model_exclude_unset=True,
    responses=_ERRORS,  # type: ignore[arg-type]
    summary="文章中の語を、深さの分だけ段ごとに定義文で置き換える",
)
def transform(
    body: TransformRequest,
    request: Request,
    services: Annotated[Services, Depends(get_services)],
) -> TransformResponse:
    """文章を変換する。CPUを使うため同期関数にする(FastAPIがスレッドプールで動かす)。"""
    # 生成した文字数の枠は、入力検証(400)の後に判定する(機能設計書「ミドルウェアと処理の順番」の
    # 10)。依存関数(dependencies=)にすると、FastAPI が本文の検証より先に実行するため、ここで呼ぶ
    check_generated_chars(request)
    # リクエストのログには文字数と深さだけを出す(本文は出さない)
    log = {"depth": body.depth, "chars": len(body.text)}
    request.state.transform_log = log
    service = services.transform
    # [P1: F6] 見出し語の指定を番号に直す。辞書に無い指定は使わず、meta で知らせる
    exclusions = services.resolver.resolve_excluded(
        [LemmaRef(key.lemma, key.pos) for key in body.excluded_lemmas]
    )
    # [P1: F7] 語義の指定。除外した見出し語への指定は使わない(除外が優先)
    overrides = services.resolver.resolve_overrides(
        [SenseRef(key.lemma, key.pos, key.synset_id) for key in body.sense_overrides],
        exclusions.lemma_ids,
    )
    result = service.transform(
        body.text,
        body.depth,
        excluded=exclusions.lemma_ids,
        sense_overrides=overrides.by_lemma_id,
    )
    # 生成した文字数は変換の後に記録する(次の変換の受付で判定する)
    limiter: RateLimiter = request.app.state.rate_limiter
    limiter.record_generated(rate_limit_key(request), result.generated_chars)
    view = service.view(result)
    reached = len(view.stages) - 1
    log.update(reached_depth=reached, generated_chars=result.generated_chars)
    truncation = (
        None
        if result.truncation is None
        else Truncation(
            depth=result.truncation.depth,
            reason=result.truncation.reason,
            max_stage_chars=limits.MAX_STAGE_CHARS,
        )
    )
    first = view.first_stage
    meta = services.meta.meta()
    return TransformResponse(
        stages=[_to_stage(stage) for stage in view.stages],
        meta=TransformMeta(
            depth=body.depth,
            reached_depth=reached,
            truncation=truncation,
            first_stage=StageCounts(
                word_count=first.word_count,
                excluded_count=first.excluded_count,
                replaced_count=first.replaced_count,
                cannot_inflect_count=first.cannot_inflect_count,
                inflectable_count=first.inflectable_count,
            ),
            ignored_excluded_lemmas=[
                LemmaKey(lemma=ref.surface, pos=ref.pos) for ref in exclusions.ignored
            ],
            ignored_sense_overrides=[
                SenseOverride(lemma=ref.surface, pos=ref.pos, synset_id=ref.synset_id)
                for ref in overrides.ignored
            ],
            dictionary_version=meta.dictionary_version,
            attribution=meta.attribution,
        ),
    )


def _to_stage(stage: response_builder.StageView) -> Stage:
    return Stage(
        depth=stage.depth,
        text=stage.text,
        char_count=stage.char_count,
        segments=[_to_segment(s) for s in stage.segments],
    )


def _to_segment(segment: response_builder.Segment) -> TextSegment | WordSegment:
    """値があるときだけ項目を入れる(response_model_exclude_unset で、入れなかった項目を省く)。

    type は判別子のため、既定値でも省かれないよう明示して渡す。
    """
    if isinstance(segment, response_builder.TextSegment):
        if segment.origin is None:
            return TextSegment(type="text", text=segment.text)
        return TextSegment(type="text", text=segment.text, origin=segment.origin)
    optional = {
        key: value
        for key, value in (
            ("lemma", segment.lemma),
            ("synset_id", segment.synset_id),
            ("representative_lemma", segment.representative_lemma),
            ("origin", segment.origin),
            ("carried_from", segment.carried_from),
        )
        if value is not None
    }
    return WordSegment(
        type="word",
        word_index=segment.word_index,
        text=segment.text,
        pos=segment.pos,
        status=segment.status,
        **optional,  # type: ignore[arg-type]
    )
