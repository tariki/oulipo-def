# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/schemas/meta.py
"""GET /api/v1/meta のレスポンス。"""

from deflit.api.schemas.base import CamelModel


class LimitsSchema(CamelModel):
    """入力の上限と利用制限の値。"""

    max_chars: int
    depth_min: int
    depth_max: int
    depth_default: int
    max_stage_chars: int
    max_excluded_lemmas: int
    max_sense_overrides: int
    transform_requests_per_minute: int
    sense_requests_per_minute: int
    auxiliary_requests_per_minute: int
    generated_chars_per_minute: int


class MetaResponse(CamelModel):
    """辞書のバージョン、上限、出典。"""

    dictionary_version: str
    limits: LimitsSchema
    attribution: str
