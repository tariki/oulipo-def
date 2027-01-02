# 流用元: oulipo-s-7@b2c3771 server/src/s7/app.py
"""FastAPIアプリの組み立て。

ミドルウェアの登録順、ルーター・静的ファイルの登録、辞書の読み込みのスレッド
(docs/repository-structure.md「app.py」)。変換処理の部品は composition.py が組み立てる。
起動: uvicorn --factory deflit.app:create_app --no-access-log
"""

import os
import threading
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware

from deflit.api.dependencies import Services
from deflit.api.error_handlers import register_error_handlers
from deflit.api.middleware.body_size_limit import BodySizeLimitMiddleware
from deflit.api.middleware.internal_error import InternalErrorMiddleware
from deflit.api.middleware.rate_limiter import RateLimiter, RateLimitMiddleware
from deflit.api.middleware.request_logging import RequestLoggingMiddleware
from deflit.api.middleware.security_headers import SecurityHeadersMiddleware
from deflit.api.middleware.startup_gate import StartupGateMiddleware
from deflit.api.openapi_description import DESCRIPTION, tidy_openapi
from deflit.api.routers import docs, events, health, meta, senses, transform
from deflit.api.static_files import SpaStaticFiles, has_built_web
from deflit.composition import build_app_services
from deflit.config import Settings, load_settings
from deflit.logging_config import configure_logging, log_app, log_error
from deflit.services.meta_service import MetaService

ServicesLoader = Callable[[Settings], Services]
FailureHandler = Callable[[BaseException], None]


def create_app(
    settings: Settings | None = None,
    load_services: ServicesLoader | None = None,
    on_load_failure: FailureHandler | None = None,
    rate_limiter: RateLimiter | None = None,
) -> FastAPI:
    """設定からアプリを作る。

    Args:
        settings: 実行時の設定。省略すると環境変数から読む。
        load_services: 変換用辞書を読み込んでサービスを組み立てる関数(テストで差し替える)。
        on_load_failure: 読み込みに失敗したときの処理。既定はプロセスを終了する。
        rate_limiter: 利用制限(テストで上限を変える)。回数のミドルウェアと、生成した文字数の判定の
            両方が同じものを使う。

    Returns:
        ルーターとミドルウェアを登録したアプリ。
    """
    resolved = settings if settings is not None else load_settings(os.environ)
    configure_logging(resolved.log_format, resolved.log_level)
    ready = threading.Event()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # 待ち受けるポートは Uvicorn の --port が決めるため、ログには出さない
        log_app("起動しました")
        # 画面の配信と /healthz を止めないよう、辞書は待ち受けを始めてから別スレッドで読み込む
        threading.Thread(
            target=_load,
            args=(
                app,
                resolved,
                load_services or _load_services,
                on_load_failure or _terminate,
                ready,
            ),
            name="dictionary-loader",
            daemon=True,
        ).start()
        yield
        log_app("終了しました")

    app = FastAPI(
        title="定義文学メーカー API",
        description=DESCRIPTION,
        version="1",
        # API仕様書は画面と同じ見出しの帯を付けるため、routers/docs.py が返す
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    generate_openapi = app.openapi
    app.openapi = lambda: tidy_openapi(generate_openapi())  # type: ignore[method-assign]
    app.state.ready = ready
    app.state.rate_limiter = rate_limiter or RateLimiter()
    register_error_handlers(app)
    for router in (
        health.router,
        transform.router,
        senses.router,
        meta.router,
        events.router,
        docs.router,
    ):
        app.include_router(router)
    # 画面はビルド済みのときだけ配信する(開発中は Vite の開発サーバーが配信する)。
    # ルーターより後に足し、どのルーターにも当たらないパスだけを受け持つ
    if has_built_web(resolved.static_dir):
        app.mount("/", SpaStaticFiles(resolved.static_dir))
    _add_middlewares(app, resolved, ready)
    return app


def _add_middlewares(app: FastAPI, settings: Settings, ready: threading.Event) -> None:
    """機能設計書「ミドルウェアと処理の順番」の内側から順に足す(後に足したものほど外側)。"""
    app.add_middleware(InternalErrorMiddleware)
    app.add_middleware(
        RateLimitMiddleware,
        limiter=app.state.rate_limiter,
        trusted_proxy_hops=settings.trusted_proxy_hops,
    )
    app.add_middleware(StartupGateMiddleware, is_ready=ready.is_set)
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Deflit-Client"],
        expose_headers=["Retry-After"],
        max_age=86400,
    )


def _load(
    app: FastAPI,
    settings: Settings,
    load_services: ServicesLoader,
    on_failure: FailureHandler,
    ready: threading.Event,
) -> None:
    started = time.perf_counter()
    try:
        services = load_services(settings)
    except Exception as error:
        log_error("辞書の読み込みに失敗しました", error)
        on_failure(error)
        return
    app.state.services = services
    log_app(
        "辞書を読み込みました",
        dictionary_version=services.meta.meta().dictionary_version,
        duration_ms=round((time.perf_counter() - started) * 1000),
    )
    ready.set()


def _load_services(settings: Settings) -> Services:
    """本物の変換用辞書とSudachiを読み込み、サービスを組み立てる(composition.py と同じ組み立て)。"""
    built = build_app_services(settings.dictionary_path)
    return Services(
        transform=built.transform,
        meta=MetaService(built.transform.dictionary_version),
        resolver=built.resolver,
        senses=built.senses,
    )


def _terminate(_: BaseException) -> None:
    """読み込みに失敗したら、プロセスを終えてホスティング先に再起動させる。

    読み込みは別スレッドのため例外を投げても止まらない。ログを出した後に終了コード1で終える。
    """
    os._exit(1)
