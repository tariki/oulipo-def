# 流用元: oulipo-s-7@b2c3771 server/tests/integration/api/test_body_size_limit.py
"""本文の大きさの上限(1MB)。Content-Length あり・chunked の両方。"""

import json
from collections.abc import Iterator

from fastapi.testclient import TestClient

LIMIT = 1_048_576


def _body_of_size(size: int) -> bytes:
    """ちょうど size バイトの、検証を通る本文(text を空白で埋める)。"""
    head = json.dumps({"depth": 1, "text": "猫"}).encode()[:-2]  # 末尾の '"}' を除く
    padding = size - len(head) - 2
    return head + b" " * padding + b'"}'


def test_body_over_limit_with_content_length_is_413(client: TestClient) -> None:
    response = client.post(
        "/api/v1/transform",
        content=b"x" * (LIMIT + 1),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_body_at_limit_is_accepted(client: TestClient) -> None:
    body = _body_of_size(LIMIT)
    assert len(body) == LIMIT

    response = client.post(
        "/api/v1/transform", content=body, headers={"Content-Type": "application/json"}
    )

    # 本文の大きさでは断らない(text が2,000文字を超えるため、文字数で断る)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "TEXT_TOO_LONG"


def _chunks(total: int, size: int = 65_536) -> Iterator[bytes]:
    sent = 0
    while sent < total:
        chunk = min(size, total - sent)
        sent += chunk
        yield b"x" * chunk


def test_chunked_body_over_limit_is_413(client: TestClient) -> None:
    # Given: Content-Length の無い(chunked の)本文
    response = client.post(
        "/api/v1/transform",
        content=_chunks(LIMIT + 1),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413


def test_chunked_body_within_limit_is_passed_through(client: TestClient) -> None:
    body = json.dumps({"text": "猫が走った。", "depth": 1}).encode()

    response = client.post(
        "/api/v1/transform",
        content=iter([body[:10], body[10:]]),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 200
    assert response.json()["stages"][1]["text"] == "ネコ科の動物が速く進んだ。"


def test_maximum_valid_request_fits_in_limit(client: TestClient) -> None:
    """機能設計書「本文の最大サイズ」の最悪のケース(約550KB)でも413にならない。

    2,000文字(補助面の文字)を \\uXXXX のサロゲートペアで書き、見出し語100文字の除外・語義の指定を
    各200個付ける(P1の項目は、提供するまで知らない項目として無視される)。
    """
    lemma = "🐈" * 100
    body = json.dumps(
        {
            "text": "🐈" * 2_000,
            "depth": 5,
            "excludedLemmas": [{"lemma": lemma, "pos": "n"}] * 200,
            "senseOverrides": [{"lemma": lemma, "pos": "n", "synsetId": "02121620-n"}] * 200,
        },
        ensure_ascii=True,
    ).encode()
    assert len(body) < LIMIT

    response = client.post(
        "/api/v1/transform", content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 200
