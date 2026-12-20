# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/schemas/events.py
"""POST /api/v1/events のリクエスト(機能設計書「アクセス解析(匿名)」)。

S+7との違い: 段の切り替え(stage_view)を足し、変換のイベントの項目を深さと置き換えの集計にする。

受け付けるイベントと項目は決まったものだけ。知らない項目は捨てる(ログにも出さない)。
"""

from typing import Annotated, Literal

from pydantic import ConfigDict, Field, StringConstraints

from deflit.api.schemas.base import CamelModel
from deflit.domain import limits
from deflit.domain.errors import ErrorCode

PageViewId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{16}$")]
# 件数の項目は0〜100,000(機能設計書「変換リクエストとレスポンス」の AnalyticsEvent)
Count = Annotated[int, Field(ge=0, le=100_000)]
TransformSeq = Annotated[int, Field(ge=1, le=10_000)]
StageDepth = Annotated[int, Field(ge=limits.DEPTH_MIN, le=limits.DEPTH_MAX)]


class _Event(CamelModel):
    model_config = ConfigDict(strict=True, extra="ignore")

    page_view_id: PageViewId


class PageViewEvent(_Event):
    """変換画面を開いた。"""

    event: Literal["page_view"]


class TransformEvent(_Event):
    """利用者の1回の変換の操作が終わった(成功・失敗とも)。"""

    event: Literal["transform"]
    transform_seq: TransformSeq
    depth: StageDepth
    chars_bucket: Literal["le100", "le500", "le2000"]
    success: bool
    reached_depth: Annotated[int, Field(ge=0, le=limits.DEPTH_MAX)] | None = None
    word_count: Count | None = None
    excluded_count: Count | None = None
    replaced_count: Count | None = None
    cannot_inflect_count: Count | None = None
    inflectable_count: Count | None = None
    error_code: ErrorCode | Literal["NETWORK_ERROR"] | None = None


class StageViewEvent(_Event):
    """段を切り替えた(表示中の段の深さ)。"""

    event: Literal["stage_view"]
    transform_seq: TransformSeq
    depth: StageDepth


class CopyEvent(_Event):
    """表示中の段の文章をコピーした。"""

    event: Literal["copy"]
    transform_seq: TransformSeq
    depth: StageDepth


AnalyticsEvent = Annotated[
    PageViewEvent | TransformEvent | StageViewEvent | CopyEvent, Field(discriminator="event")
]
