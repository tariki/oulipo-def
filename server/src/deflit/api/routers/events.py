# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/routers/events.py
"""POST /api/v1/events(EventsRouter)。画面専用の匿名のアクセス解析。

辞書を使わないため、起動中も受け付ける。IPアドレスとUser-Agentは記録しない。
"""

from fastapi import APIRouter, Response

from deflit.api.schemas.errors import ErrorResponse
from deflit.api.schemas.events import AnalyticsEvent
from deflit.logging_config import log_event

router = APIRouter()


@router.post(
    "/api/v1/events",
    status_code=204,
    response_class=Response,
    responses={
        400: {"model": ErrorResponse, "description": "イベントの項目の形式が違う"},
        413: {"model": ErrorResponse, "description": "本文が1MBを超える"},
        429: {
            "model": ErrorResponse,
            "description": "利用制限を超えた(Retry-After の秒数後に再試行する)",
        },
    },
    summary="画面専用の解析用。外部からの利用は想定しない",
)
async def post_event(event: AnalyticsEvent) -> Response:
    """イベントを構造化ログに1行出す(kind = analytics)。"""
    log_event(event.model_dump(by_alias=True, exclude_none=True))
    return Response(status_code=204)
