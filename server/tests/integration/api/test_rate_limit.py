# 流用元: oulipo-s-7@b2c3771 server/tests/integration/api/test_rate_limit.py
"""利用制限の回数と生成した文字数の429と Retry-After(機能設計書「RateLimiter」)。"""

import json
from collections.abc import Callable

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from deflit.api.dependencies import Services
from deflit.api.middleware.rate_limiter import RateLimiter
from deflit.config import load_settings
from deflit.domain.errors import RateLimitedError


def test_transform_count_limit(client: TestClient) -> None:
    # Given: 変換の枠(30回/分)を使い切る
    for _ in range(30):
        assert client.post("/api/v1/transform", json={"text": "猫", "depth": 1}).status_code == 200

    # When
    response = client.post("/api/v1/transform", json={"text": "猫", "depth": 1})

    # Then
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"
    assert 1 <= int(response.headers["Retry-After"]) <= 60
    assert response.json()["error"]["details"] == {
        "retryAfter": int(response.headers["Retry-After"])
    }
    # 画面の補助の枠は別
    assert client.get("/api/v1/meta").status_code == 200


def test_generated_chars_limit_uses_total_so_far(make_app: Callable[..., FastAPI]) -> None:
    # Given: 生成した文字数の上限を10文字にした利用制限。「猫」の深さ1は「ネコ科の動物」(6文字)
    app = make_app(rate_limiter=RateLimiter(generated_chars_per_minute=10))
    with TestClient(app) as client:
        assert app.state.ready.wait(timeout=5)
        body = {"text": "猫", "depth": 1}
        first = client.post("/api/v1/transform", json=body)  # 合計0 → 受け付けて6を記録
        # 入力検証で断るリクエストは、判定も記録もしない
        invalid = client.post("/api/v1/transform", json={"text": "猫", "depth": 0})
        second = client.post("/api/v1/transform", json=body)  # 合計6(上限未満) → 12を記録

        # When: 合計が上限以上
        over = client.post("/api/v1/transform", json=body)
        # 枠を超えていても、入力の誤りは先に400で知らせる(入力検証の後に枠を判定するため)
        invalid_while_over = client.post("/api/v1/transform", json={"text": "", "depth": 9})

    # Then
    assert (first.status_code, invalid.status_code, second.status_code) == (200, 400, 200)
    assert over.status_code == 429
    assert over.json()["error"]["code"] == "RATE_LIMITED"
    assert over.headers["Retry-After"] == "60"
    assert invalid_while_over.status_code == 400
    assert invalid_while_over.json()["error"]["code"] == "INVALID_DEPTH"


def test_preflight_is_not_counted(client: TestClient) -> None:
    for _ in range(40):
        response = client.options(
            "/api/v1/transform",
            headers={"Origin": "https://example.com", "Access-Control-Request-Method": "POST"},
        )
        assert response.status_code == 200

    assert client.post("/api/v1/transform", json={"text": "猫", "depth": 1}).status_code == 200


def test_trusted_proxy_uses_forwarded_address(make_app: Callable[..., FastAPI]) -> None:
    # Given: 1段のプロキシを信頼する
    app = make_app(load_settings({"DEFLIT_TRUSTED_PROXY_HOPS": "1"}))
    with TestClient(app) as client:
        assert app.state.ready.wait(timeout=5)

        def meta(forwarded: str) -> int:
            return client.get("/api/v1/meta", headers={"X-Forwarded-For": forwarded}).status_code

        # When: 利用者Aが画面の補助の枠(120回/分)を使い切る
        for _ in range(120):
            meta("203.0.113.1")
        limited = meta("203.0.113.1")
        # 先頭を偽装しても、プロキシが付けた末尾の値で数える
        spoofed = meta("198.51.100.1, 203.0.113.1")
        other = meta("203.0.113.2")

    # Then
    assert (limited, spoofed, other) == (429, 429, 200)


def test_startup_503_is_not_counted(make_app: Callable[..., FastAPI]) -> None:
    """起動中の503は利用制限の回数に数えない(StartupGate が先に返す)。"""
    app = make_app(
        load_services=lambda _: (_ for _ in ()).throw(RuntimeError()),
        on_load_failure=lambda _: None,
    )
    with TestClient(app) as client:
        for _ in range(35):
            assert client.get("/api/v1/meta").status_code == 503

    assert app.state.rate_limiter.key_count() == 0


def test_busy_transform_is_429_and_not_recorded(
    make_app: Callable[..., FastAPI],
    small_services: Services,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Given: 変換の同時実行の空きを待ちきれない(TransformService が RateLimitedError を投げる)
    def busy(*args: object, **kwargs: object) -> None:
        raise RateLimitedError(5)

    limiter = RateLimiter(generated_chars_per_minute=10)
    app = make_app(rate_limiter=limiter)
    with TestClient(app) as client:
        assert app.state.ready.wait(timeout=5)
        monkeypatch.setattr(small_services.transform, "transform", busy)

        # When
        response = client.post("/api/v1/transform", json={"text": "猫", "depth": 1})

    # Then: 429 と Retry-After。生成した文字数は記録しない
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "5"
    assert response.json()["error"]["code"] == "RATE_LIMITED"
    assert limiter.check_generated("testclient") is None
    requests = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    [entry] = [e for e in requests if e["kind"] == "request"]
    assert (entry["status"], entry["errorCode"]) == (429, "RATE_LIMITED")
