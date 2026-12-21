# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/routers/senses.py
"""POST /api/v1/senses(SenseRouter。[P1: F7])。

機能設計書「SenseRouter」。S+7との違い: GET のクエリではなく、POST の本文で見出し語と品詞を受け取る
(見出し語は入力文から取り出した語で、URL はホスティング先のアクセスログに残るため)。
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from deflit.api.dependencies import Services, get_services
from deflit.api.schemas.errors import ErrorResponse
from deflit.api.schemas.senses import SenseItemSchema, SenseListRequest, SenseListResponse

router = APIRouter()

_ERRORS = {
    status: {"model": ErrorResponse, "description": description}
    for status, description in [
        (400, "lemma が無い・空・100文字を超える、pos が n・v・a 以外"),
        (404, "見出し語が辞書に無い(LEMMA_NOT_FOUND)"),
        (413, "本文が1MBを超える"),
        (429, "利用制限を超えた(Retry-After の秒数後に再試行する)"),
        (503, "起動中(Retry-After の秒数後に再試行する)"),
    ]
}


@router.post(
    "/api/v1/senses",
    response_model=SenseListResponse,
    responses=_ERRORS,  # type: ignore[arg-type]
    summary="見出し語が持つ語義の一覧",
)
def list_senses(
    body: SenseListRequest,
    services: Annotated[Services, Depends(get_services)],
) -> SenseListResponse:
    """見出し語の語義を、順位の順に、定義文とその概念の見出し語つきで返す。"""
    result = services.senses.list_senses(body.lemma, body.pos)
    return SenseListResponse(
        lemma=result.lemma,
        pos=result.pos,
        senses=[
            SenseItemSchema(
                synset_id=s.synset_id,
                rank=s.rank,
                definition=s.definition,
                lemmas=list(s.lemmas),
                auto_selectable=s.auto_selectable,
            )
            for s in result.senses
        ],
    )
