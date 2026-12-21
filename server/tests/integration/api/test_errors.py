# 流用元: oulipo-s-7@b2c3771 server/tests/integration/api/test_errors.py
"""エラーコードの一覧と、入力の型の厳しさ(機能設計書「入力の型の厳しさ」「エラーレスポンスの形式」)。"""

import json
from collections.abc import Callable
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _error(response: Any) -> dict[str, Any]:
    error: dict[str, Any] = response.json()["error"]
    return error


@pytest.mark.parametrize(
    ("body", "code"),
    [
        # text(機能設計書「入力の型の厳しさ」: 無い・null は INVALID_REQUEST)
        ({"depth": 1}, "INVALID_REQUEST"),
        ({"text": None}, "INVALID_REQUEST"),
        ({"text": 1}, "INVALID_REQUEST"),
        ({"text": ""}, "TEXT_EMPTY"),
        ({"text": " 　\n\t"}, "TEXT_EMPTY"),
        # depth(省略は3。null は省略とは扱わない)
        ({"text": "猫", "depth": None}, "INVALID_DEPTH"),
        ({"text": "猫", "depth": "3"}, "INVALID_DEPTH"),
        ({"text": "猫", "depth": 3.0}, "INVALID_DEPTH"),
        ({"text": "猫", "depth": True}, "INVALID_DEPTH"),
        ({"text": "猫", "depth": 0}, "INVALID_DEPTH"),
        ({"text": "猫", "depth": 6}, "INVALID_DEPTH"),
        # 本文がオブジェクトでない
        ([], "INVALID_REQUEST"),
        ("猫", "INVALID_REQUEST"),
        # [P1: F6] excludedLemmas(機能設計書「8. 除外と語義の指定の検証」)
        ({"text": "猫", "excludedLemmas": {"lemma": "猫", "pos": "n"}}, "INVALID_REQUEST"),
        ({"text": "猫", "excludedLemmas": [{"lemma": "", "pos": "n"}]}, "INVALID_REQUEST"),
        ({"text": "猫", "excludedLemmas": [{"lemma": "猫" * 101, "pos": "n"}]}, "INVALID_REQUEST"),
        ({"text": "猫", "excludedLemmas": [{"lemma": "猫", "pos": "r"}]}, "INVALID_REQUEST"),
        ({"text": "猫", "excludedLemmas": [{"lemma": 1, "pos": "n"}]}, "INVALID_REQUEST"),
        ({"text": "猫", "excludedLemmas": [{"lemma": "猫"}]}, "INVALID_REQUEST"),
        ({"text": "猫", "excludedLemmas": None}, "INVALID_REQUEST"),
        # [P1: F7] senseOverrides
        ({"text": "猫", "senseOverrides": [{"lemma": "猫", "pos": "n"}]}, "INVALID_REQUEST"),
        (
            {"text": "猫", "senseOverrides": [{"lemma": "猫", "pos": "n", "synsetId": "x"}]},
            "INVALID_REQUEST",
        ),
        (
            {
                "text": "猫",
                "senseOverrides": [
                    {"lemma": f"語{i}", "pos": "n", "synsetId": "00000000-n"} for i in range(201)
                ],
            },
            "INVALID_REQUEST",
        ),
        (
            {"text": "猫", "excludedLemmas": [{"lemma": f"語{i}", "pos": "n"} for i in range(201)]},
            "INVALID_REQUEST",
        ),
    ],
)
def test_invalid_body_is_400(client: TestClient, body: object, code: str) -> None:
    response = client.post("/api/v1/transform", json=body)

    assert response.status_code == 400
    assert _error(response)["code"] == code
    assert _error(response)["message"]


@pytest.mark.parametrize(
    ("body", "code"),
    [
        # JSONの形式と text の型 → depth → text の中身 の順に、最初の1つだけを返す
        ({"text": 1, "depth": 0}, "INVALID_REQUEST"),
        ({"text": "", "depth": 0}, "INVALID_DEPTH"),
        ({"text": "猫" * 2_001, "depth": "3"}, "INVALID_DEPTH"),
        ({"depth": None}, "INVALID_REQUEST"),
    ],
)
def test_first_error_in_documented_order(client: TestClient, body: object, code: str) -> None:
    response = client.post("/api/v1/transform", json=body)

    assert _error(response)["code"] == code


def test_unknown_fields_are_ignored(client: TestClient) -> None:
    # 新しい項目を足した版の画面が古いサーバーを呼んでも動くように
    body = {"text": "猫", "depth": 1, "lastStageOnly": True, "x": 1}

    response = client.post("/api/v1/transform", json=body)

    assert response.status_code == 200


def test_200_excluded_lemmas_are_accepted(client: TestClient) -> None:
    keys = [{"lemma": f"語{i}", "pos": "n"} for i in range(200)]

    response = client.post("/api/v1/transform", json={"text": "猫", "excludedLemmas": keys})

    assert response.status_code == 200
    assert len(response.json()["meta"]["ignoredExcludedLemmas"]) == 200


def test_non_json_content_type_is_invalid_request(client: TestClient) -> None:
    response = client.post(
        "/api/v1/transform", content='{"text": "猫"}', headers={"Content-Type": "text/plain"}
    )

    assert response.status_code == 400
    assert _error(response)["code"] == "INVALID_REQUEST"


def test_text_too_long_reports_counts(client: TestClient) -> None:
    # Given: 補助面の文字(サロゲートペア)も1文字と数える
    text = "🐈" * 2_001

    # When
    response = client.post("/api/v1/transform", json={"text": text, "depth": 1})

    # Then
    assert response.status_code == 400
    error = _error(response)
    assert error["code"] == "TEXT_TOO_LONG"
    assert error["details"] == {"maxChars": 2_000, "actualChars": 2_001}
    assert "2,001" in error["message"]


def test_lone_surrogate_is_invalid_request(client: TestClient) -> None:
    """JSONの \\ud800 のような書き方で送れる単独のサロゲートは、入力検証で断る。"""
    body = '{"text": "\\u732b\\ud800", "depth": 1}'

    response = client.post(
        "/api/v1/transform", content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 400
    assert _error(response)["code"] == "INVALID_REQUEST"


def test_malformed_json_is_invalid_request(client: TestClient) -> None:
    response = client.post(
        "/api/v1/transform",
        content=b'{"text": "\xe7\x8c',
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 400
    assert _error(response)["code"] == "INVALID_REQUEST"


def test_unexpected_error_is_500_without_internal_details(
    make_app: Callable[..., FastAPI],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Given: 変換の中で、本文を含むメッセージの例外が起きる
    def broken(text: str, *args: object, **kwargs: object) -> None:
        raise RuntimeError(f"失敗: {text}")

    app = make_app()
    with TestClient(app, raise_server_exceptions=False) as client:
        assert app.state.ready.wait(timeout=5)
        monkeypatch.setattr(app.state.services.transform, "transform", broken)

        # When
        response = client.post("/api/v1/transform", json={"text": "秘密の本文", "depth": 1})

    # Then: 応答とログに本文も例外のメッセージも出ない
    assert response.status_code == 500
    assert _error(response) == {
        "code": "INTERNAL_ERROR",
        "message": "変換に失敗しました。時間をおいてお試しください",
    }
    output = capsys.readouterr().out
    assert "秘密" not in output
    entries = [json.loads(line) for line in output.splitlines()]
    [error_entry] = [e for e in entries if e["severity"] == "ERROR"]
    assert error_entry["exceptionType"] == "RuntimeError"
    [request_entry] = [e for e in entries if e["kind"] == "request"]
    assert (request_entry["status"], request_entry["errorCode"]) == (500, "INTERNAL_ERROR")
