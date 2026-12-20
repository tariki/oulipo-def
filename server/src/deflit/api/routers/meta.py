# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/routers/meta.py
"""GET /api/v1/meta(MetaRouter)。"""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends

from deflit.api.dependencies import Services, get_services
from deflit.api.schemas.errors import ErrorResponse
from deflit.api.schemas.meta import LimitsSchema, MetaResponse

router = APIRouter()


@router.get(
    "/api/v1/meta",
    response_model=MetaResponse,
    responses={
        429: {
            "model": ErrorResponse,
            "description": "利用制限を超えた(Retry-After の秒数後に再試行する)",
        },
        503: {"model": ErrorResponse, "description": "起動中(Retry-After の秒数後に再試行する)"},
    },
    summary="辞書のバージョン、入力の上限、利用制限、出典",
)
async def get_meta(services: Annotated[Services, Depends(get_services)]) -> MetaResponse:
    """画面の準備中の確認にも使うため、変換が混んでいても詰まらないよう非同期関数にする。"""
    meta = services.meta.meta()
    return MetaResponse(
        dictionary_version=meta.dictionary_version,
        limits=LimitsSchema(**asdict(meta.limits)),
        attribution=meta.attribution,
    )
