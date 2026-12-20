# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/schemas/errors.py
"""エラーレスポンスの形式(機能設計書「エラーレスポンスの形式」)。"""

from deflit.api.schemas.base import CamelModel
from deflit.domain.errors import ErrorCode


class ErrorBody(CamelModel):
    """エラーの中身。"""

    code: ErrorCode
    message: str
    details: dict[str, int] | None = None


class ErrorResponse(CamelModel):
    """エラーレスポンス。"""

    error: ErrorBody
