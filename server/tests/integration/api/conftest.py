# 流用元: oulipo-s-7@b2c3771 server/tests/integration/api/conftest.py
"""APIの統合テストの共通フィクスチャ。

小さな変換用辞書(small_dictionary)を、サーバーと同じ組み立て(composition)で読み込む。サービスは
セッションごとに1回だけ組み立て、アプリ(利用制限などの状態)はテストごとに作る。読み込みのスレッドが
終わるまで待ってから返す。S+7との違い: 偽物の Tokenizer ではなく本物のSudachiを使う(定義文の解析と
同じく、活用の情報が要るため)。
"""

from collections.abc import Callable, Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from deflit.api.dependencies import Services
from deflit.api.middleware.rate_limiter import RateLimiter
from deflit.app import create_app
from deflit.composition import build_app_services
from deflit.config import Settings, load_settings
from deflit.services.meta_service import MetaService
from fixtures.sample_wordnet import SmallDictionary


@pytest.fixture(scope="session")
def small_services(small_dictionary: SmallDictionary) -> Services:
    """小さな辞書で組み立てたサービス。"""
    built = build_app_services(small_dictionary.path)
    return Services(
        transform=built.transform,
        meta=MetaService(built.transform.dictionary_version),
        resolver=built.resolver,
        senses=built.senses,
    )


def _fail_test(error: BaseException) -> None:
    raise AssertionError("辞書の読み込みに失敗しました") from error


@pytest.fixture
def make_app(small_services: Services) -> Callable[..., FastAPI]:
    """テスト用のアプリを作る関数。既定では小さな辞書のサービスを読み込む。"""

    def make(
        settings: Settings | None = None,
        load_services: Callable[[Settings], Services] | None = None,
        on_load_failure: Callable[[BaseException], None] = _fail_test,
        rate_limiter: RateLimiter | None = None,
    ) -> FastAPI:
        return create_app(
            settings or load_settings({}),
            load_services=load_services or (lambda _: small_services),
            on_load_failure=on_load_failure,
            rate_limiter=rate_limiter,
        )

    return make


@pytest.fixture
def client(make_app: Callable[..., FastAPI]) -> Iterator[TestClient]:
    """読み込みが終わったアプリの TestClient。"""
    app = make_app()
    with TestClient(app) as test_client:
        assert app.state.ready.wait(timeout=5)
        yield test_client


def failing_load(_: Settings) -> Services:
    """読み込みが終わらない状態(503のまま)を作るための、必ず失敗する読み込み。"""
    raise RuntimeError("テスト用の読み込みの失敗")


def ignore_failure(_: BaseException) -> None:
    """読み込みの失敗を無視する(プロセスを終えない)。"""
