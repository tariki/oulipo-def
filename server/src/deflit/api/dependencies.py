# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/dependencies.py
"""ルーターに渡すサービスの取得(FastAPIの Depends)。

サービスは app.py が起動後に組み立てて app.state.services に入れる。読み込み中の呼び出しは
StartupGate が503で断るため、ここに来るときは必ず読み込み済み。
"""

from dataclasses import dataclass

from fastapi import Request

from deflit.api.middleware.rate_limiter import RateLimiter
from deflit.domain.errors import RateLimitedError
from deflit.services.meta_service import MetaService
from deflit.services.request_resolver import RequestResolver
from deflit.services.sense_service import SenseService
from deflit.services.transform_service import TransformService


@dataclass(frozen=True, slots=True)
class Services:
    """ルーターが使うサービス。"""

    transform: TransformService
    meta: MetaService
    resolver: RequestResolver
    senses: SenseService


def get_services(request: Request) -> Services:
    """読み込み済みのサービスを返す。"""
    services: Services | None = getattr(request.app.state, "services", None)
    if services is None:
        # StartupGate を通っているため起きない。起きたら組み立ての誤り(500になる)
        raise RuntimeError("services are not loaded")
    return services


def rate_limit_key(request: Request) -> str:
    """回数の利用制限(RateLimitMiddleware)が残した、接続元のキー。"""
    key: str | None = getattr(request.state, "rate_limit_key", None)
    if key is None:
        # 回数の利用制限を通っていない。対象のパスの設定の誤りで、生成した文字数の制限が黙って
        # 無効にならないよう500にする
        raise RuntimeError("rate limit key is missing")
    return key


def check_generated_chars(request: Request) -> None:
    """生成した文字数の利用制限。入力検証の後に判定するため、変換のルーターの本体から呼ぶ。

    機能設計書「RateLimiter」: 変換の前には生成する文字数が分からないため、直近60秒間のこれまでの
    合計で判定する(今回の分は変換の後に記録する)。

    Raises:
        RateLimitedError: 直近60秒間の生成した文字数の合計が上限以上のとき。
    """
    limiter: RateLimiter = request.app.state.rate_limiter
    retry_after = limiter.check_generated(rate_limit_key(request))
    if retry_after is not None:
        raise RateLimitedError(retry_after)
